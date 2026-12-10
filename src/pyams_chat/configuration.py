#
# Copyright (c) 2015-2026 Thierry Florac <tflorac AT ulthar.net>
# All Rights Reserved.
#
# This software is subject to the provisions of the Zope Public License,
# Version 2.1 (ZPL).  A copy of the ZPL should accompany this distribution.
# THIS SOFTWARE IS PROVIDED "AS IS" AND ANY AND ALL EXPRESS OR IMPLIED
# WARRANTIES ARE DISCLAIMED, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
# WARRANTIES OF TITLE, MERCHANTABILITY, AGAINST INFRINGEMENT, AND FITNESS
# FOR A PARTICULAR PURPOSE.
#

"""PyAMS_chat.configuration module

This module provides the *chat* entry of the MyAMS.js application configuration, used
by the MyAMS client to open its websocket connection.
"""

from myams_js.interfaces import IExtensionRegistration
from pyams_chat.interfaces import CHAT_WS_ENDPOINT_SETTING, REST_WS_TICKET_ROUTE, \
    WS_HEARTBEAT_TIMEOUT, WS_HEARTBEAT_TIMEOUT_SETTING
from pyams_utils.registry import get_current_registry, utility_config
from pyams_utils.request import query_request

__docformat__ = 'restructuredtext'


@utility_config(name='chat.configuration',
                provides=IExtensionRegistration)
class ChatConfigurationRegistration:
    """MyAMS chat configuration registration utility"""

    name = 'MyAMS chat configuration'
    key = 'chat'

    @property
    def configuration(self):
        """Websocket configuration; no websocket connection is opened without endpoint"""
        settings = get_current_registry().settings
        ws_url = settings.get(CHAT_WS_ENDPOINT_SETTING)
        if not ws_url:
            return None
        request = query_request()
        return {
            'ws_url': ws_url,
            'ticket_url': request.route_url(REST_WS_TICKET_ROUTE),
            'heartbeat_timeout': int(settings.get(WS_HEARTBEAT_TIMEOUT_SETTING,
                                                  WS_HEARTBEAT_TIMEOUT))
        }
