#
# Copyright (c) 2015-2019 Thierry Florac <tflorac AT ulthar.net>
# All Rights Reserved.
#
# This software is subject to the provisions of the Zope Public License,
# Version 2.1 (ZPL).  A copy of the ZPL should accompany this distribution.
# THIS SOFTWARE IS PROVIDED "AS IS" AND ANY AND ALL EXPRESS OR IMPLIED
# WARRANTIES ARE DISCLAIMED, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
# WARRANTIES OF TITLE, MERCHANTABILITY, AGAINST INFRINGEMENT, AND FITNESS
# FOR A PARTICULAR PURPOSE.
#

"""PyAMS_chat.interfaces module

This module defines main chat interfaces.
"""

from zope.interface import Attribute, Interface
from zope.schema import Bool, Choice, Dict, Field, Object, Text, TextLine, URI

from pyams_skin.interfaces import BOOTSTRAP_STATUS

from pyams_chat import _


CHAT_PING_ROUTE = 'pyams_chat.ping'
'''REST chat API route name'''

CHAT_PING_PATH = '/chat-ping'
'''REST chat API default path'''

CHAT_JWT_REFRESH_ROUTE = 'pyams_chat.jwt_refresh'
'''REST JWT refresh API route name'''

CHAT_JWT_REFRESH_PATH = '/api/auth/jwt/token'
'''REST JWT refresh API default path'''

CHAT_JWT_VERIFY_ROUTE = 'pyams_chat.jwt_verify'
'''REST JWT verify API route name'''

CHAT_JWT_VERIFY_PATH = '/api/auth/jwt/verify'
'''REST JWT verify API default path'''

CHAT_WS_ENDPOINT_SETTING = 'pyams_chat.ws_endpoint'
'''Chat websocket endpoint URL configuration setting name'''

REST_WS_TICKET_ROUTE = 'pyams_chat.rest.ws_ticket'
'''REST chat websocket ticket API route name'''

REST_WS_TICKET_PATH = '/api/chat/ws-ticket'
'''REST chat websocket ticket API default path'''

WS_TICKET_PREFIX_SETTING = 'pyams_chat.ws_ticket_prefix'
'''Redis key prefix of websocket tickets configuration setting name'''

WS_TICKET_PREFIX = 'chat:ws-ticket:'
'''Default Redis key prefix of websocket tickets'''

WS_TICKET_TTL_SETTING = 'pyams_chat.ws_ticket_ttl'
'''Websocket ticket time-to-live (in seconds) configuration setting name'''

WS_TICKET_TTL = 30
'''Default websocket ticket time-to-live, in seconds'''

WS_HEARTBEAT_TIMEOUT_SETTING = 'pyams_chat.ws_heartbeat_timeout'
'''MyAMS client websocket heartbeat timeout (in milliseconds) configuration setting name'''

WS_HEARTBEAT_TIMEOUT = 75000
'''Default MyAMS client websocket heartbeat timeout, in milliseconds (0 to disable)'''

REST_NOTIFICATIONS_ROUTE = 'pyams_chat.rest.notifications'
'''REST chat notifications API route'''

REST_NOTIFICATIONS_PATH = '/api/chat/notifications'
'''REST chat notifications API default path'''

REST_NOTIFICATIONS_COUNT_ROUTE = 'pyams_chat.rest.notifications.count'
'''REST chat notifications count API route'''

REST_NOTIFICATIONS_COUNT_PATH = '/api/chat/notifications/count'
'''REST chat notifications count API default path'''


class IChatActionPayload(Interface):
    """Chat message action interface"""

    type = TextLine(title=_("Action type"))

    target = TextLine(title=_("Action target URL"),
                      description=_("Target URL for redirect, content, modal or api"),
                      required=False)

    method = Choice(title=_("Action HTTP method"),
                    description=_("HTTP method for API action"),
                    values=('GET', 'POST', 'PUT', 'DELETE'),
                    required=False,
                    default='GET')

    container_id = TextLine(title=_("Action container ID"),
                            description=_("Container ID, used for content type"),
                            required=False)

    open_in_new_tab = Bool(title=_("Open action in new tab"),
                           description=_("Open action in new tab"),
                           required=False,
                           default=False)

    event = TextLine(title=_("Action event name"),
                     description=_("Event name to emit"),
                     required=False)

    payload = Dict(title=_("Action payload"),
                   description=_("API payload sent to the server"),
                   key_type=TextLine(),
                   required=False)


class IChatNotificationPayload(Interface):
    """Chat notification payload interface"""

    sender = TextLine(title=_("Message sender"),
                      description=_("Message sender, used in notifications contents"),
                      required=False)

    title = TextLine(title=_("Message title"),
                     description=_("Message title, used in notifications contents"),
                     required=False)

    message = Text(title=_("Message content"),
                   description=_("Message content, used in notifications contents"),
                   required=False)

    timestamp = TextLine(title=_("Message timestamp in ISO-8601 format"))

    status = Choice(title=_("Message status"),
                    description=_("Bootstrap variant, used to define message style"),
                    values=BOOTSTRAP_STATUS,
                    required=False,
                    default='info')

    image = URI(title=_("Message image URL"),
                required=False)

    action = Object(title=_("Message action"),
                    description=_("Message action, used to define message behavior"),
                    schema=IChatActionPayload,
                    required=False)


class IChatMessagePayload(Interface):
    """Chat message payload interface"""

    type = TextLine(title=_("Message type"))

    payload = Field(title=_("Message payload"),
                    description=_("Message payload sent to the client"),
                    required=False)


class IChatMessage(Interface):
    """Chat message interface"""

    host = TextLine(title=_("Message host name"))

    channel = TextLine(title=_("Message channel"),
                       description=_("Redis channel name"))

    category = TextLine(title=_("Message category"),
                        description=_("Message category, used to select handler which will be used to "
                                      "define message recipients"))

    timestamp = TextLine(title=_("Message timestamp in ISO-8601 format"))

    source = Dict(title=_("Message source"),
                  description=_("Attributes of the principal which emitted the notification"),
                  key_type=TextLine(),
                  value_type=TextLine())

    recipients = Dict(title=_("Message recipients"),
                      description=_("Message recipients can be principals, roles..."),
                      key_type=TextLine())

    payload = Object(title=_("Message payload"),
                     description=_("Message payload, actually sent in websockets notifications"),
                     schema=IChatMessagePayload,
                     required=False)

    user_data = Dict(title=_("Internal user data"),
                     description=_("User data used for internal usage; these data are not "
                                   "sent in notifications contents"))

    def send(self):
        """Send notification to recipients"""


class IChatMessageExtension(Interface):
    """Chat message extension interface

    These extensions, defined as adapters, can be used to add custom
    information to an existing message.

    This interface doesn't provide any method, as adapters should
    directly extend the original message.
    """

    weight = Attribute("Optional ordering weight")


class IChatMessageHandler(Interface):
    """Chat message handler interface

    This interface is used to define adapters which can be used to
    define a message target based on its category.
    """

    weight = Attribute("Optional ordering weight")

    def get_recipients(self):
        """Get message recipients"""


class IRedisChatClient(Interface):
    """Redis client interface for chat"""