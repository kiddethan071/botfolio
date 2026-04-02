"""
Celery tasks for the portfolios app.

notify_activity      — push a JSON event to a portfolio's WebSocket group.
execute_approved_trade — execute an auto-approved AgentDecision via Alpaca.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer

logger = logging.getLogger("botfolio.tasks")


def _channel_group_name(portfolio_id: int) -> str:
    return f"portfolio_{portfolio_id}"


def _push_event(portfolio_id: int, event_type: str, message: str, extra: dict | None = None) -> None:
    """
    Send a JSON event to the channel layer group for this portfolio.
    Runs synchronously — safe to call from Celery tasks.
    """
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    data = {
        "type": event_type,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **(extra or {}),
    }
    try:
        async_to_sync(channel_layer.group_send)(
            _channel_group_name(portfolio_id),
            {"type": "activity.event", "data": data},
        )
    except Exception as exc:
        logger.error("channel_layer.group_send failed: %s", exc)


@shared_task(bind=True, max_retries=0)
def notify_activity(self, portfolio_id: int, event_type: str, message: str, extra: dict | None = None) -> None:
    """Push an activity event to all WebSocket clients watching this portfolio."""
    _push_event(portfolio_id, event_type, message, extra)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def execute_approved_trade(self, decision_id: int) -> None:
    """
    Execute an auto-approved AgentDecision via Alpaca and push the result
    to the portfolio's WebSocket activity feed.
    """
    from portfolios.models import AgentDecision
    from portfolios.services.alpaca_service import execute_trade

    try:
        decision = (
            AgentDecision.objects.select_related("portfolio__user")
            .get(id=decision_id)
        )
    except AgentDecision.DoesNotExist:
        logger.error("execute_approved_trade: decision %s not found", decision_id)
        return

    portfolio = decision.portfolio

    try:
        trade = execute_trade(portfolio, decision)
        logger.info(
            "Trade executed: %s %s %s @ %s",
            trade.action, trade.quantity, trade.ticker, trade.price_at_execution,
        )
        _push_event(
            portfolio.id,
            event_type="trade",
            message=(
                f"Trade executed: {trade.action.upper()} {trade.quantity} {trade.ticker} "
                f"@ ${trade.price_at_execution}"
            ),
            extra={
                "ticker": trade.ticker,
                "action": trade.action,
                "quantity": str(trade.quantity),
                "price": str(trade.price_at_execution),
                "decision_id": decision_id,
            },
        )
    except Exception as exc:
        logger.error("execute_approved_trade failed for decision %s: %s", decision_id, exc)
        _push_event(
            portfolio.id,
            event_type="error",
            message=f"Trade execution failed for {decision.ticker}: {exc}",
            extra={"decision_id": decision_id, "ticker": decision.ticker},
        )
        # Retry on transient errors (network, rate limit).
        raise self.retry(exc=exc)
