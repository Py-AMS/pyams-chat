Changelog
=========

3.0.2
-----
 - updated doctests

3.0.1
-----
 - updated package dependencies

3.0.0
-----
 - updated Python support for versions 3.9 to 3.15
 - migrated to PyAMS v3
 - added REST API service (*GET /api/chat/ws-ticket*) delivering short-lived, single-use
   websocket authentication tickets stored in Redis with the principal chat context, as required
   by PyAMS_chat_ws 3.0 (*pyams_chat.ws_ticket_prefix* and *pyams_chat.ws_ticket_ttl* settings)
 - added *chat* entry to MyAMS.js application configuration (websocket URL from
   *pyams_chat.ws_endpoint* setting, ticket URL, and heartbeat timeout from
   *pyams_chat.ws_heartbeat_timeout* setting)

2.1.5
-----
 - removed principals IDs from notifications messages

2.1.4
-----
 - updated settings configuration keys
 - added support for Python 3.12

2.1.3
-----
 - updated notifications badge handler

2.1.2
-----
 - removed notification message for unavailable principals

2.1.1
-----
 - updated REST API route name and configuration setting name

2.1.0
-----
 - added support for modal target to chat messages

2.0.0
-----
 - migrated to Pyramid 2.0

1.1.9
-----
 - updated Colander API schemas for better OpenAPI specifications
 - added support for Python 3.11

1.1.8
-----
 - added CORS validators and OPTIONS handler to REST services

1.1.7
-----
 - PyAMS_security interfaces refactoring
 - added support for Python 3.10

1.1.6
-----
 - Pypi upload error!

1.1.5
-----
 - version mismatch

1.1.4
-----
 - updated service worker notifications handler

1.1.3
-----
 - doctest correction

1.1.2
-----
 - updated PyAMS_chat module registration
 - added image support to notifications

1.1.1
-----
 - doctests updates

1.1.0
-----
 - added service worker to handle websockets messages and notifications
 - updated messages filtering in notifications getter

1.0.3
-----
 - use all request effective principals instead of only main principal ID to filter
   notifications
 - remove interval before restarting websocket connection check

1.0.2
-----
 - added exception handler in Javascript chat package

1.0.1
-----
 - added missing translations
 - updated doctests

1.0.0
-----
 - initial release
