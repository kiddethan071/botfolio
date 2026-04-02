"""
Bot token authentication for internal OpenClaw → Django endpoints.

OpenClaw sends:  Authorization: Bearer <raw_token>
Django validates the raw token against the bcrypt hash stored in BotConfig.

This authentication class is separate from user JWT auth and is only
applied to endpoints under /api/agent/.
"""
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from portfolios.models import BotConfig
from portfolios.services.portfolio_service import verify_bot_token


class BotTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None  # Not a bot token request — try next authenticator.

        raw_token = auth_header[len("Bearer "):]
        if not raw_token:
            raise AuthenticationFailed("Empty bot token.")

        # Find the matching BotConfig by brute-force bcrypt check.
        # N is bounded by the number of portfolios — acceptable for now.
        # Phase 2 can optimize with a token prefix index if needed.
        # Note: do NOT filter by is_running — OpenClaw must be able to
        # authenticate regardless of bot state (e.g. to read config when stopped).
        for config in BotConfig.objects.select_related("portfolio__user").all():
            if verify_bot_token(config.portfolio, raw_token):
                # Return (user, token) — DRF convention.
                return (config.portfolio.user, raw_token)

        raise AuthenticationFailed("Invalid or expired bot token.")
