"""WSGI config — used only for non-async fallback. Prefer ASGI in production."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "botfolio.settings.dev")

application = get_wsgi_application()
