#
# Copyright (c) 2015-2021 Thierry Florac <tflorac AT ulthar.net>
# All Rights Reserved.
#
# This software is subject to the provisions of the Zope Public License,
# Version 2.1 (ZPL).  A copy of the ZPL should accompany this distribution.
# THIS SOFTWARE IS PROVIDED "AS IS" AND ANY AND ALL EXPRESS OR IMPLIED
# WARRANTIES ARE DISCLAIMED, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
# WARRANTIES OF TITLE, MERCHANTABILITY, AGAINST INFRINGEMENT, AND FITNESS
# FOR A PARTICULAR PURPOSE.
#

"""PyAMS_chat.message module

This message defines main chat message class.
"""

import json
from datetime import datetime, timezone
from json import JSONEncoder

from zope.schema.fieldproperty import FieldProperty

from pyams_chat.include import get_client
from pyams_chat.interfaces import IChatMessage, IChatMessageExtension, IChatMessageHandler, IChatActionPayload, \
    IChatMessagePayload, IChatNotificationPayload
from pyams_file.image import get_image_selection
from pyams_security.interfaces.base import IPrincipalInfo
from pyams_security.utility import get_principal
from pyams_utils.adapter import ContextAdapter, adapter_config, get_adapter_weight
from pyams_utils.dict import camel_dict
from pyams_utils.factory import create_object, factory_config
from pyams_utils.interfaces import IJSONConverter

try:
    from pyams_zmi.interfaces.configuration import IZMIConfiguration
    from pyams_zmi.interfaces.profile import IUserProfile
except ImportError:
    IZMIConfiguration = None
    IUserProfile = None


__docformat__ = 'restructuredtext'


@factory_config(IChatActionPayload)
class ChatActionPayload:
    """Chat action payload object"""

    type = FieldProperty(IChatActionPayload['type'])
    target = FieldProperty(IChatActionPayload['target'])
    method = FieldProperty(IChatActionPayload['method'])
    container_id = FieldProperty(IChatActionPayload['container_id'])
    open_in_new_tab = FieldProperty(IChatActionPayload['open_in_new_tab'])
    event = FieldProperty(IChatActionPayload['event'])
    payload = FieldProperty(IChatActionPayload['payload'])

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            if key in IChatActionPayload:
                setattr(self, key, value)


@adapter_config(required=IChatActionPayload,
                provided=IJSONConverter)
class ChatActionPayloadExporter(ContextAdapter):
    """Chat action payload JSON exporter"""

    def to_json(self):
        """Convert chat message action to JSON"""
        action = self.context
        result = {
            'type': action.type,
            'target': action.target,
            'containerId': action.container_id,
            'method': action.method,
            'openInNewTab': action.open_in_new_tab,
            'event': action.event
        }
        payload_exporter = IJSONConverter(action.payload, None)
        result['payload'] = payload_exporter.to_json() if action.payload is not None else action.payload
        return result


@factory_config(IChatNotificationPayload)
class ChatNotificationPayload:
    """Chat notification payload object"""

    sender = FieldProperty(IChatNotificationPayload['sender'])
    title = FieldProperty(IChatNotificationPayload['title'])
    message = FieldProperty(IChatNotificationPayload['message'])
    timestamp = FieldProperty(IChatNotificationPayload['timestamp'])
    status = FieldProperty(IChatNotificationPayload['status'])
    image = FieldProperty(IChatNotificationPayload['image'])
    action = FieldProperty(IChatNotificationPayload['action'])
    
    def __init__(self, **kwargs):
        if 'action' in kwargs:
            action = kwargs.pop('action')
            if not IChatActionPayload.providedBy(action):
                action = create_object(IChatActionPayload, **action)
            self.action = action
        for key, value in kwargs.items():
            if key in IChatNotificationPayload:
                setattr(self, key, value)
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc).isoformat()


@adapter_config(required=IChatNotificationPayload,
                provided=IJSONConverter)
class ChatNotificationPayloadExporter(ContextAdapter):
    """Chat notification payload JSON exporter"""

    def to_json(self):
        """Convert chat message notification to JSON"""
        notification = self.context
        result = {
            'sender': notification.sender,
            'title': notification.title,
            'message': notification.message,
            'timestamp': notification.timestamp,
            'status': notification.status,
            'image': notification.image
        }
        action_exporter = IJSONConverter(notification.action, None)
        if action_exporter is not None:
            result['action'] = action_exporter.to_json()
        return result


@factory_config(IChatMessagePayload)
class ChatMessagePayload:
    """Chat message payload object"""

    type = FieldProperty(IChatMessagePayload['type'])
    payload = FieldProperty(IChatMessagePayload['payload'])

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            if key in IChatMessagePayload:
                setattr(self, key, value)


@adapter_config(required=IChatMessagePayload,
                provided=IJSONConverter)
class ChatMessagePayloadExporter(ContextAdapter):
    """Chat message payload JSON exporter"""

    def to_json(self):
        """Convert chat message payload to JSON"""
        payload = self.context
        result = {
            'type': payload.type,
        }
        payload_exporter = IJSONConverter(payload.payload, None)
        result['payload'] = payload_exporter.to_json() if payload_exporter is not None else payload.payload
        return result


@factory_config(IChatMessage)
class ChatMessage:  # pylint: disable=too-many-instance-attributes
    """Chat message object"""

    host = FieldProperty(IChatMessage['host'])
    channel = FieldProperty(IChatMessage['channel'])
    category = FieldProperty(IChatMessage['category'])
    timestamp = FieldProperty(IChatMessage['timestamp'])
    source = FieldProperty(IChatMessage['source'])
    recipients = FieldProperty(IChatMessage['recipients'])
    payload = FieldProperty(IChatMessage['payload'])
    user_data = FieldProperty(IChatMessage['user_data'])

    context = None
    source_id = None

    @classmethod
    def create_empty_message(cls, request):
        """Create new empty message"""
        return ChatMessage(request,
                           category='')

    def __init__(self, request, **settings):
        self.context = settings.pop('context', request.context)
        self.request = request
        self.host = settings.pop('host', request.host_url)
        self.channel = settings.pop('channel',
                                    request.registry.settings.get('pyams_chat.channel_name'))
        self.category = settings.pop('category', None)
        self.timestamp = datetime.now(timezone.utc).isoformat()
        source = settings.pop('source', None)
        if not source:
            source = request.authenticated_userid
        if IPrincipalInfo.providedBy(source):  # pylint: disable=no-value-for-parameter
            source = source.id
        self.source_id = source
        if 'payload' in settings:
            payload = settings.pop('payload')
            if not IChatMessagePayload.providedBy(payload):
                payload = create_object(IChatMessagePayload, **payload)
            self.payload = payload
        self.user_data = settings

    def send(self):
        """Get message source and target and publish to Redis"""
        self.get_source(self.source_id)
        self.get_recipients()
        self.publish()

    def get_source(self, principal_id=None):
        """Get message source"""
        if principal_id is None:
            principal_id = self.request.principal.id
        principal = get_principal(self.request, principal_id)
        self.source = {
            'id': principal.id,
            'title': principal.title
        }
        for _adapter in sorted(
                self.request.registry.getAdapters((self,), IChatMessageExtension),
                key=get_adapter_weight):
            pass  # adapters should automatically extend current message
        # check user profile
        avatar = None
        if IUserProfile is not None:
            profile = IUserProfile(principal, None)
            if profile is not None:
                avatar = profile.get_avatar(size='128x128')
        if (avatar is None) and (IZMIConfiguration is not None):
            configuration = IZMIConfiguration(self.request.root, None)
            if configuration is not None:
                avatar = get_image_selection(configuration.favicon, 'square', '128x128',
                                             self.request)
        if avatar is not None:
            self.source['avatar'] = avatar

    def get_recipients(self):
        """Get message recipients"""
        recipients = {}
        handler = self.request.registry.queryAdapter(self, IChatMessageHandler,
                                                     name=self.category)
        if handler is not None:
            recipients = handler.get_recipients()
        self.recipients = recipients

    def publish(self):
        """Convert message to JSON and publish to Redis channel"""
        client = getattr(self.request, 'redis_chat_client', None)
        if client is None:
            client = get_client(self.request)
        if client is not None:
            json_data = json.dumps(self)
            client.publish(self.channel, json_data)


@adapter_config(required=IChatMessage,
                provided=IJSONConverter)
class ChatMessageExporter(ContextAdapter):
    """Chat message JSON exporter"""
    
    def to_json(self):
        """Convert chat message to JSON"""
        message = self.context
        result = {
            'host': message.host,
            'channel': message.channel,
            'category': message.category,
            'timestamp': message.timestamp,
            'source': message.source,
            'recipients': message.recipients
        }
        payload_exporter = IJSONConverter(message.payload, None)
        if payload_exporter is not None:
            result['payload'] = payload_exporter.to_json()
        return camel_dict(result)


class ChatMessageEncoder(JSONEncoder):
    """Chat message encoder"""

    def default(self, obj):  # pylint: disable=arguments-renamed
        exporter = IJSONConverter(obj, None)
        if exporter is not None:
            return exporter.to_json()
        return super().default(obj)
