"""
Django Channels WebSocket consumer for the activity feed.

Each connected React client joins the group for their portfolio:
    portfolio_<portfolio_id>

Messages pushed to that group by Celery tasks are forwarded to the browser.

Authentication: the JWT access token is passed as a query string parameter
(?token=<access_token>) because browser WebSocket APIs cannot set custom headers.
We validate it manually in connect() — AuthMiddlewareStack only handles sessions.
"""
import json
import logging
from urllib.parse import parse_qs

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken

logger = logging.getLogger("botfolio.consumers")


def _channel_group_name(portfolio_id: int) -> str:
    return f"portfolio_{portfolio_id}"


class ActivityFeedConsumer(AsyncWebsocketConsumer):
    """
    Accepts connections at: ws/portfolio/<portfolio_id>/
    Pushes JSON activity events to the browser in real time.
    """

    async def connect(self):
        portfolio_id = self.scope["url_route"]["kwargs"]["portfolio_id"]

        # --- JWT authentication ---
        qs = parse_qs(self.scope.get("query_string", b"").decode())
        token_list = qs.get("token", [])
        if not token_list:
            await self.close(code=4001)
            return

        try:
            validated = AccessToken(token_list[0])
            user_id = validated["user_id"]
        except (InvalidToken, TokenError):
            await self.close(code=4001)
            return

        # --- Verify portfolio belongs to user ---
        portfolio = await self._get_portfolio(user_id, portfolio_id)
        if portfolio is None:
            await self.close(code=4003)
            return

        self.portfolio_id = portfolio_id
        self.group_name = _channel_group_name(portfolio_id)

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info("WS connected: portfolio=%s user=%s", portfolio_id, user_id)

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    # Receive text from browser (not used — feed is read-only)
    async def receive(self, text_data=None, bytes_data=None):
        pass

    # --- Channel layer event handlers ---

    async def activity_event(self, event):
        """Forward an activity event pushed by a Celery task to the browser."""
        await self.send(text_data=json.dumps(event["data"]))

    # --- DB helpers (run in thread pool via sync_to_async) ---

    @sync_to_async
    def _get_portfolio(self, user_id: int, portfolio_id: int):
        from portfolios.models import Portfolio
        return (
            Portfolio.objects.filter(
                id=portfolio_id,
                user_id=user_id,
                is_active=True,
            ).first()
        )
