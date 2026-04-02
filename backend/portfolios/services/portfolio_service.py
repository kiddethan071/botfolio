"""
Portfolio service — business logic for portfolio and bot config management.

All views delegate to functions here. Never put this logic in views or models.
"""
from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

import bcrypt
from django.db import transaction
from django.utils import timezone

from portfolios.models import (
    AgentDecision,
    BotConfig,
    Portfolio,
    RISK_DEFAULTS,
    RiskLevel,
)

if TYPE_CHECKING:
    from users.models import User


# ---------------------------------------------------------------------------
# Portfolio
# ---------------------------------------------------------------------------

def get_active_portfolio(user: "User") -> Portfolio | None:
    """Return the user's active portfolio, or None if they have none."""
    return (
        Portfolio.objects.select_related("botconfig")
        .filter(user=user, is_active=True)
        .first()
    )


@transaction.atomic
def create_portfolio(user: "User", name: str, starting_capital: float) -> Portfolio:
    """
    Create a portfolio with default BotConfig. Only one active portfolio per user
    is allowed — deactivate any existing active portfolio first.
    """
    Portfolio.objects.filter(user=user, is_active=True).update(is_active=False)

    portfolio = Portfolio.objects.create(
        user=user,
        name=name,
        starting_capital=starting_capital,
        current_cash=starting_capital,
        total_value=starting_capital,
        is_active=True,
    )

    defaults = RISK_DEFAULTS[RiskLevel.CONSERVATIVE]
    BotConfig.objects.create(
        portfolio=portfolio,
        risk_level=RiskLevel.CONSERVATIVE,
        allocated_capital=starting_capital,
        **defaults,
    )

    return portfolio


# ---------------------------------------------------------------------------
# BotConfig
# ---------------------------------------------------------------------------

def update_bot_config(portfolio: Portfolio, validated_data: dict) -> BotConfig:
    """Update bot configuration fields. Does not start or stop the bot."""
    config = portfolio.botconfig
    for field, value in validated_data.items():
        setattr(config, field, value)
    config.save()
    return config


def start_bot(portfolio: Portfolio) -> BotConfig:
    """Enable bot execution. Requires Alpaca keys to be set on the user."""
    if not portfolio.user.alpaca_key_is_set:
        raise ValueError("Alpaca API keys must be set before starting the bot.")
    config = portfolio.botconfig
    config.is_running = True
    config.save(update_fields=["is_running", "updated_at"])
    return config


def stop_bot(portfolio: Portfolio) -> BotConfig:
    """Disable bot execution."""
    config = portfolio.botconfig
    config.is_running = False
    config.save(update_fields=["is_running", "updated_at"])
    return config


# ---------------------------------------------------------------------------
# Bot auth token management
# ---------------------------------------------------------------------------

def rotate_bot_token(portfolio: Portfolio) -> str:
    """
    Generate a new bot auth token, store its bcrypt hash, and return the
    raw token once. The caller must transmit this to OpenClaw immediately
    — it cannot be retrieved again.
    """
    raw_token = secrets.token_urlsafe(32)
    hashed = bcrypt.hashpw(raw_token.encode(), bcrypt.gensalt()).decode()
    config = portfolio.botconfig
    config.token_hash = hashed
    config.save(update_fields=["token_hash", "updated_at"])
    return raw_token


def verify_bot_token(portfolio: Portfolio, raw_token: str) -> bool:
    """Verify a raw bot token against the stored bcrypt hash."""
    stored_hash = portfolio.botconfig.token_hash
    if not stored_hash:
        return False
    return bcrypt.checkpw(raw_token.encode(), stored_hash.encode())


# ---------------------------------------------------------------------------
# Agent decision approval queue
# ---------------------------------------------------------------------------

def get_pending_decisions(portfolio: Portfolio) -> "QuerySet[AgentDecision]":
    return AgentDecision.objects.filter(portfolio=portfolio, status=AgentDecision.Status.PENDING)


def approve_decision(decision: AgentDecision) -> AgentDecision:
    """Mark a pending decision as approved. Trade execution happens in agent_api."""
    if decision.status != AgentDecision.Status.PENDING:
        raise ValueError(f"Cannot approve a decision with status '{decision.status}'.")
    decision.status = AgentDecision.Status.APPROVED
    decision.resolved_at = timezone.now()
    decision.save(update_fields=["status", "resolved_at", "updated_at"])
    return decision


def reject_decision(decision: AgentDecision) -> AgentDecision:
    if decision.status != AgentDecision.Status.PENDING:
        raise ValueError(f"Cannot reject a decision with status '{decision.status}'.")
    decision.status = AgentDecision.Status.REJECTED
    decision.resolved_at = timezone.now()
    decision.save(update_fields=["status", "resolved_at", "updated_at"])
    return decision
