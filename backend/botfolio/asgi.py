"""
ASGI config for botfolio project.
Handles both HTTP (Django) and WebSocket (Django Channels) connections.
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "botfolio.settings.dev")

# Initialize Django ASGI app early to populate the app registry before
# importing routing modules that reference models.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

# WebSocket URL patterns are defined in portfolios.routing (Phase 4).
# Placeholder until consumers are implemented.
websocket_urlpatterns: list = []

try:
    from portfolios import routing as portfolios_routing
    websocket_urlpatterns = portfolios_routing.websocket_urlpatterns
except ImportError:
    pass

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(URLRouter(websocket_urlpatterns))
        ),
    }
)
