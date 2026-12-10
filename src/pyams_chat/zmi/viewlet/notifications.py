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

"""PyAMS_chat.zmi.viewlet.notifications module

This module defines a viewlet which can be used to display user notifications.
"""

from myams_js.ui import FieldMapping, ui_config
from pyams_chat.interfaces import REST_NOTIFICATIONS_COUNT_PATH, REST_NOTIFICATIONS_COUNT_ROUTE, \
    REST_NOTIFICATIONS_PATH, REST_NOTIFICATIONS_ROUTE
from pyams_chat.zmi.viewlet.interfaces import IUserNotificationsViewletManager
from pyams_security.interfaces.names import UNKNOWN_PRINCIPAL_ID
from pyams_viewlet.manager import TemplateBasedViewletManager, WeightOrderedViewletManager, \
    viewletmanager_config
from pyams_zmi.interfaces import IAdminLayer
from pyams_zmi.interfaces.viewlet import IPageHeaderViewletManager

__docformat__ = 'restructuredtext'


@ui_config(component='header.notifications',
           mappings={
               'request': FieldMapping({
                   'url': lambda req, ctx: req.registry.settings.get(f'{REST_NOTIFICATIONS_ROUTE}_route.path',
                                                                     REST_NOTIFICATIONS_PATH),
                   'count_url': lambda req, ctx: req.registry.settings.get(f'{REST_NOTIFICATIONS_COUNT_ROUTE}_route.path',
                                                                           REST_NOTIFICATIONS_COUNT_PATH)
               }, prefix='props.config')
           })
@viewletmanager_config(name='pyams.user-notifications',
                       layer=IAdminLayer,
                       manager=IPageHeaderViewletManager, weight=850,
                       provides=IUserNotificationsViewletManager)
class UserNotificationsViewlet(TemplateBasedViewletManager, WeightOrderedViewletManager):
    """User notifications viewlet manager"""

    def __new__(cls, context, request, view, manager=None):  # pylint: disable=unused-argument
        principal = request.principal
        if principal.id == UNKNOWN_PRINCIPAL_ID:
            return None
        return WeightOrderedViewletManager.__new__(cls)

    render_empty = True
