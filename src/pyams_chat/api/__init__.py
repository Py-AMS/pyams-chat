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

"""PyAMS_chat.api module

This module provides REST API for chat services.
"""

import json
import sys
import secrets
from datetime import datetime, timezone

from colander import Integer, MappingSchema, SchemaNode, SequenceSchema, String, drop
from cornice import Service
from cornice.validators import colander_validator
from pyramid.httpexceptions import HTTPOk, HTTPServiceUnavailable, HTTPUnauthorized

from myams_js.action import ActionInfo
from pyams_chat.interfaces import IChatMessageHandler, REST_NOTIFICATIONS_COUNT_ROUTE, REST_NOTIFICATIONS_ROUTE, \
    REST_WS_TICKET_ROUTE, WS_TICKET_PREFIX, WS_TICKET_PREFIX_SETTING, WS_TICKET_TTL, WS_TICKET_TTL_SETTING
from pyams_chat.message import ChatMessage
from pyams_security.interfaces.base import USE_INTERNAL_API_PERMISSION
from pyams_security.rest import check_cors_origin, set_cors_headers
from pyams_utils.dict import DotDict, camel_dict
from pyams_utils.rest import BaseStatusSchema, STATUS, StringListSchema, rest_responses
from pyams_utils.timezone import tztime

__docformat__ = 'restructuredtext'


TEST_MODE = sys.argv[-1].endswith('/test')


class PrincipalInfo(MappingSchema):
    """Base principal info"""
    id = SchemaNode(String(),
                    description="Principal ID")
    title = SchemaNode(String(),
                       description="Principal title")


class Principal(PrincipalInfo):
    """Principal schema"""
    principals = StringListSchema(description="List of inner sub-principals supported "
                                              "by this principal (including roles)")


class ChatContext(BaseStatusSchema):
    """User chat context schema"""
    principal = Principal(description="Context principal")
    context = MappingSchema(description="Chat events categories subscribed by the principal")


class NotificationSource(PrincipalInfo):
    """Notification source"""
    avatar = SchemaNode(String(),
                        description="URL of principal avatar",
                        missing=drop)


class Notification(MappingSchema):
    """Notification schema"""
    host = SchemaNode(String(),
                      description="Message host name")
    channel = SchemaNode(String(),
                         description="Message channel")
    action = ActionInfo(description="Message action",
                        missing=drop)
    category = SchemaNode(String(),
                          description="Message category")
    status = SchemaNode(String(),
                        description="Message status")
    title = SchemaNode(String(),
                       description="Message title")
    message = SchemaNode(String(),
                         description="Message content")
    image = SchemaNode(String(),
                       description="Message image URL",
                       missing=drop)
    source = NotificationSource(description="Message source")
    timestamp = SchemaNode(String(),
                           description="Message timestamp, in ISO-8601 format")


class NotificationsList(SequenceSchema):
    """Notifications list schema"""
    notification = Notification()


class NotificationsResults(MappingSchema):
    """Notifications results schema"""
    timestamp = SchemaNode(String(),
                           description="Notifications timestamp, in ISO-8601 format")
    notifications = NotificationsList(description="Notifications list")


#
# Websocket ticket service
#

def get_chat_context(request):
    """Description of chat service context"""
    principal = request.principal
    message = ChatMessage.create_empty_message(request)
    identity = request.identity
    principals = identity.get('principals', ()) if identity is not None else ()
    adapters = [
        name
        for name, adapter in request.registry.getAdapters((message, ),
                                                          IChatMessageHandler)
    ]
    return {
        'status': STATUS.SUCCESS.value,
        'principal': {
            'id': principal.id,
            'title': principal.title,
            'principals': list(principals)
        },
        'context': {
            '*': adapters
        }
    }


class WebsocketTicket(BaseStatusSchema):
    """Websocket ticket schema"""

    ticket = SchemaNode(String(),
                        description="Single-use websocket authentication ticket")

    expires_in = SchemaNode(Integer(),
                            description="Ticket time-to-live, in seconds")


ws_ticket_service = Service(name=REST_WS_TICKET_ROUTE,
                            pyramid_route=REST_WS_TICKET_ROUTE,
                            description="PyAMS chat websocket ticket API")


@ws_ticket_service.options(validators=(check_cors_origin, set_cors_headers))
def ws_ticket_options(request):  # pylint: disable=unused-argument
    """Websocket ticket service OPTIONS handler"""
    return ''


class WebsocketTicketServiceGetResponse(MappingSchema):
    """Websocket ticket service getter response"""

    body = WebsocketTicket()


ws_ticket_service_get_responses = rest_responses.copy()
ws_ticket_service_get_responses[HTTPOk.code] = WebsocketTicketServiceGetResponse(
    description="Websocket authentication ticket")


@ws_ticket_service.get(validators=(check_cors_origin, set_cors_headers),
                       response_schemas=ws_ticket_service_get_responses)
def get_ws_ticket(request):
    """Websocket ticket getter

    The websocket server (see PyAMS_chat_ws package) can't receive the JWT token of the
    browser client, so the client first requests a short-lived, single-use ticket from
    this service, and provides it in the query string of the websocket URL.

    The ticket is stored in the Redis server shared with the websocket server, with the
    principal chat context and the host for which it was issued; the websocket server
    consumes it atomically.
    """
    if request.authenticated_userid is None:
        raise HTTPUnauthorized()
    client = request.redis_chat_client
    if client is None:
        raise HTTPServiceUnavailable()
    settings = request.registry.settings
    prefix = settings.get(WS_TICKET_PREFIX_SETTING, WS_TICKET_PREFIX)
    ttl = int(settings.get(WS_TICKET_TTL_SETTING, WS_TICKET_TTL))
    context = get_chat_context(request)
    context.pop('status', None)
    ticket = secrets.token_urlsafe(32)
    client.redis.set(f'{prefix}{ticket}', json.dumps({
        'principal_id': request.principal.id,
        'host': request.host_url,
        'context': context
    }), ex=ttl)
    return {
        'status': STATUS.SUCCESS.value,
        'ticket': ticket,
        'expires_in': ttl
    }


#
# Notifications service
#

NOTIFICATIONS_CHUNK_SIZE = 20
"""Default number of notifications loaded from Redis in a single request"""


def iter_redis_list(redis, key, chunk_size=NOTIFICATIONS_CHUNK_SIZE):
    """Lazy iterator over the items of a Redis list

    Items are loaded by chunks of *chunk_size* elements using LRANGE, so that only the
    chunks which are really consumed by the caller are transferred from the Redis server.

    Because new items can be pushed (and old items trimmed) by the websocket server between
    two chunks, indexes may be shifted; already returned items are then skipped to avoid
    duplicates.
    """
    seen = set()
    start = 0
    while True:
        chunk = redis.lrange(key, start, start + chunk_size - 1)
        if not chunk:
            return
        for item in chunk:
            if item in seen:
                continue
            seen.add(item)
            yield item
        if len(chunk) < chunk_size:
            return
        start += chunk_size


class NotificationsGetterQuery(MappingSchema):
    """Notifications getter query schema"""

    limit = SchemaNode(Integer(),
                       description="Maximum number of notifications to return",
                       missing=drop)

    before = SchemaNode(String(),
                        description="Timestamp of the first notification to return, in ISO-8601 format",
                        missing=drop)


class NotificationsGetterRequest(MappingSchema):
    """Notifications getter request schema"""

    querystring = NotificationsGetterQuery(missing=drop)


notifications_service = Service(name=REST_NOTIFICATIONS_ROUTE,
                                pyramid_route=REST_NOTIFICATIONS_ROUTE,
                                description='PyAMS chat notifications API')


@notifications_service.options(validators=(check_cors_origin, set_cors_headers))
def notifications_options(request):  # pylint: disable=unused-argument
    """Notifications service OPTIONS handler"""
    return ''


class NotificationsServiceGetResponse(MappingSchema):
    """Notifications service getter response"""

    body = NotificationsResults()


notifications_service_get_responses = rest_responses.copy()
notifications_service_get_responses[HTTPOk.code] = NotificationsServiceGetResponse(
    description="List of current notifications")


@notifications_service.get(permission=USE_INTERNAL_API_PERMISSION,
                           schema=NotificationsGetterRequest(),
                           validators=(check_cors_origin, colander_validator, set_cors_headers),
                           response_schemas=notifications_service_get_responses)
def get_notifications(request):
    """REST notifications service"""

    class Marker:
        """Marker class for next notification"""
        last = None

    def filter_messages(messages):
        """Filter user notifications"""
        identity = request.identity
        principals = identity.get('principals', ()) if identity is not None else ()
        count = 0
        for message in messages:
            # limit results length
            if limit and (count >= limit):
                break
            if isinstance(message, (str, bytes)):
                message = json.loads(message)
            # don't get messages from other hosts
            if message.get('host') != request.host_url:
                continue
            # don't get messages from current user
            if message.get('source', {}).get('id', None) == request.principal.id:
                continue
            # filter message targets
            recipients = message.get('recipients', {})
            if set(principals) & set(recipients.get('principals', ())):
                payload = message.get('payload', {})
                if payload and (payload.get('type') == 'notifications:new'):
                    notification_payload = payload.get('payload', {})
                    # check notification timestamp
                    notification_timestamp = notification_payload.get('timestamp')
                    if notification_timestamp:
                        notification_time = tztime(datetime.fromisoformat(notification_timestamp))
                        if before_date and (notification_time >= before_date):
                            continue
                        if last_read_date and (notification_time < last_read_date):
                            # notifications are stored from newest to oldest (LPUSH), so
                            # all remaining notifications are also older than last read date
                            end_marker.last = None
                            return
                    yield DotDict({
                        'component': 'notification.item',
                        'props': {
                            'config': {
                                'sender': notification_payload.get('sender'),
                                'title': notification_payload.get('title'),
                                'message': notification_payload.get('message'),
                                'timestamp': notification_timestamp,
                                'status': notification_payload.get('status'),
                                'image': notification_payload.get('image'),
                                'action': notification_payload.get('action'),
                            }
                        }
                    })
                    end_marker.last = notification_timestamp
                    count += 1
        else:
            end_marker.last = None

    before_date = request.get_param('before', None) if TEST_MODE else request.validated.get('querystring', {}).get('before', None)
    if before_date:
        try:
            before_date = tztime(datetime.fromisoformat(before_date))
        except ValueError:
            before_date = None
    limit = request.validated.get('querystring', {}).get('limit', None)
    last_read_date = request.validated.get('querystring', {}).get('lastRead', None)
    if last_read_date:
        try:
            last_read_date = tztime(datetime.fromisoformat(last_read_date))
        except ValueError:
            last_read_date = None
    timestamp = tztime(datetime.now(timezone.utc)).isoformat()
    client = request.redis_chat_client
    if client is None:
        return camel_dict({
            'timestamp': timestamp,
            'notifications': []
        })
    settings = request.registry.settings
    notifications_key = settings.get('pyams_chat.notifications_key', 'chat:notifications')
    chunk_size = max(int(limit or 0),
                     int(settings.get('pyams_chat.notifications_chunk_size', NOTIFICATIONS_CHUNK_SIZE)))
    notifications = iter_redis_list(client.redis,
                                    f'{notifications_key}::{request.host_url}',
                                    chunk_size)
    end_marker = Marker()
    result = {
        'timestamp': timestamp,
        'notifications': list(filter_messages(notifications or ())),
        'next': end_marker.last
    }
    return camel_dict(result)


#
# Notifications count service
#

class NotificationsCountQuery(MappingSchema):
    """Notifications count query schema"""

    lastRead = SchemaNode(String(),
                          description="Timestamp of last notifications check, in ISO-8601 format",
                          missing=drop)


class NotificationsCountRequest(MappingSchema):
    """Notifications count request schema"""

    querystring = NotificationsCountQuery(missing=drop)


class NotificationsCountResult(MappingSchema):
    """Notifications result schema"""

    unreadCount = SchemaNode(Integer(),
                             description="Number of unread notifications")


notifications_count_service = Service(name=f'{REST_NOTIFICATIONS_COUNT_ROUTE}',
                                      pyramid_route=f'{REST_NOTIFICATIONS_COUNT_ROUTE}',
                                      description='PyAMS chat notifications count API')


@notifications_count_service.options(validators=(check_cors_origin, set_cors_headers))
def notifications_count_options(request):  # pylint: disable=unused-argument
    """Notifications count service OPTIONS handler"""
    return ''


class NotificationsCountServiceGetResponse(MappingSchema):
    """Notifications count service getter response"""
    body = NotificationsCountResult()


notifications_count_service_get_responses = rest_responses.copy()
notifications_count_service_get_responses[HTTPOk.code] = NotificationsCountServiceGetResponse(
    description="Number of unread notifications")


@notifications_count_service.get(permission=USE_INTERNAL_API_PERMISSION,
                                 schema=NotificationsCountRequest(),
                                 validators=(check_cors_origin, colander_validator, set_cors_headers),
                                 response_schemas=notifications_count_service_get_responses)
def get_notifications_count(request):
    """REST notifications service"""
    result = get_notifications(request)
    return {
        'unreadCount': len(result['notifications'])
    }
