"""
Backtest service — business logic for Bot Replay simulations.

A backtest is an isolated simulation where OpenClaw makes real AI decisions
against historical Alpaca market data. No paper orders are placed.
Decisions are routed to BacktestTrade records instead of live Trade records.

Only one active backtest (running or paused) is allowed per portfolio at a time.
Date advancement uses the Alpaca trading calendar — no local weekday calculations.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction

from portfolios.models import (
    Backtest,
    BacktestPortfolioSnapshot,
    BacktestStatus,
    BacktestTrade,
)

if TYPE_CHECKING:
    from portfolios.models import Portfolio


def get_active_backtest(portfolio: "Portfolio") -> Backtest | None:
    """Return the portfolio's active (running or paused) backtest, or None."""
    return Backtest.objects.filter(
        portfolio=portfolio,
        status__in=[BacktestStatus.RUNNING, BacktestStatus.PAUSED],
    ).first()


@transaction.atomic
def start_backtest(portfolio: "Portfolio", start_date: date, end_date: date, speed: str = "max") -> Backtest:
    """
    Start a new backtest simulation.

    Validates:
    - start_date is strictly before end_date
    - No other backtest is currently active for this portfolio
    - Alpaca keys are configured (required for historical data fetching)

    Snapshots the current bot config so that live config changes during
    the simulation do not affect its decisions.
    """
    if start_date >= end_date:
        raise ValueError("start_date must be before end_date.")

    existing = get_active_backtest(portfolio)
    if existing:
        raise ValueError(
            f"A backtest is already active (status: {existing.status}). "
            "Pause or stop it before starting a new one."
        )

    if not portfolio.user.alpaca_key_is_set:
        raise ValueError(
            "Alpaca API keys must be configured before running a backtest. "
            "Please add your keys in Settings."
        )

    config = portfolio.botconfig
    capital = Decimal(str(portfolio.starting_capital))

    backtest = Backtest.objects.create(
        portfolio=portfolio,
        start_date=start_date,
        end_date=end_date,
        simulated_date=start_date,
        status=BacktestStatus.RUNNING,
        starting_capital=capital,
        current_cash=capital,
        total_value=capital,
        strategy_snapshot=config.strategy,
        watchlist_snapshot=list(config.watchlist or []),
        risk_level_snapshot=config.risk_level,
        speed=speed,
    )

    # Snapshot the starting state.
    BacktestPortfolioSnapshot.objects.create(
        backtest=backtest,
        date=start_date,
        portfolio_value=capital,
        cash=capital,
    )

    return backtest


def pause_backtest(backtest: Backtest) -> Backtest:
    if backtest.status != BacktestStatus.RUNNING:
        raise ValueError(f"Cannot pause a backtest with status '{backtest.status}'.")
    backtest.status = BacktestStatus.PAUSED
    backtest.save(update_fields=["status", "updated_at"])
    return backtest


def resume_backtest(backtest: Backtest) -> Backtest:
    if backtest.status != BacktestStatus.PAUSED:
        raise ValueError(f"Cannot resume a backtest with status '{backtest.status}'.")
    backtest.status = BacktestStatus.RUNNING
    backtest.save(update_fields=["status", "updated_at"])
    return backtest


def stop_backtest(backtest: Backtest) -> Backtest:
    if backtest.status not in (BacktestStatus.RUNNING, BacktestStatus.PAUSED):
        raise ValueError(f"Cannot stop a backtest with status '{backtest.status}'.")
    backtest.status = BacktestStatus.STOPPED
    backtest.save(update_fields=["status", "updated_at"])
    return backtest


@transaction.atomic
def record_backtest_trade(
    backtest: Backtest,
    ticker: str,
    action: str,
    quantity: Decimal,
    price: Decimal,
    confidence: str,
    reasoning: str,
) -> BacktestTrade:
    """
    Record a simulated trade and update the backtest's cash/total_value.
    BUY deducts cash; SELL adds cash.
    """
    trade = BacktestTrade.objects.create(
        backtest=backtest,
        ticker=ticker,
        action=action,
        quantity=quantity,
        price_at_execution=price,
        simulated_date=backtest.simulated_date,
        confidence=confidence,
        reasoning=reasoning,
    )

    cost = Decimal(str(quantity)) * Decimal(str(price))
    if action == "buy":
        backtest.current_cash -= cost
    else:
        backtest.current_cash += cost

    # total_value tracks the cash position (simplified — positions held at cost basis).
    backtest.total_value = backtest.current_cash
    backtest.save(update_fields=["current_cash", "total_value", "updated_at"])
    return trade


@transaction.atomic
def advance_backtest(backtest: Backtest) -> None:
    """
    Snapshot today's portfolio state, then advance simulated_date to the
    next Alpaca trading day (weekends and holidays are skipped).

    Marks the backtest as completed if the next trading day is after end_date.
    Called by BacktestCycleCompleteView after each OpenClaw cycle.
    """
    from portfolios.services.alpaca_service import get_trading_calendar

    # Snapshot the just-completed day.
    take_portfolio_snapshot(backtest)

    # Find next trading day via Alpaca calendar.
    search_start = backtest.simulated_date + timedelta(days=1)
    search_end = backtest.simulated_date + timedelta(days=30)

    try:
        trading_days = get_trading_calendar(backtest.portfolio, search_start, search_end)
    except Exception:
        # Fail-safe: if calendar call fails, step by one calendar day.
        trading_days = [search_start]

    next_day = trading_days[0] if trading_days else None

    if next_day is None or next_day > backtest.end_date:
        backtest.status = BacktestStatus.COMPLETED
        backtest.save(update_fields=["status", "updated_at"])
    else:
        backtest.simulated_date = next_day
        backtest.save(update_fields=["simulated_date", "updated_at"])


def take_portfolio_snapshot(backtest: Backtest) -> BacktestPortfolioSnapshot:
    """Record a portfolio snapshot for the current simulated_date (idempotent)."""
    snapshot, _ = BacktestPortfolioSnapshot.objects.get_or_create(
        backtest=backtest,
        date=backtest.simulated_date,
        defaults={
            "portfolio_value": backtest.total_value,
            "cash": backtest.current_cash,
        },
    )
    return snapshot


def get_backtest_results(backtest: Backtest) -> dict:
    """
    Return a full summary of a backtest's results.
    Safe to call on running, paused, completed, or stopped backtests.
    """
    trades_qs = backtest.trades.order_by("simulated_date", "created_at").values(
        "id", "ticker", "action", "quantity", "price_at_execution",
        "simulated_date", "confidence", "reasoning", "created_at",
    )
    snapshots_qs = backtest.snapshots.order_by("date").values("date", "portfolio_value", "cash")

    starting = float(backtest.starting_capital)
    ending = float(backtest.total_value)
    total_return_pct = ((ending - starting) / starting * 100) if starting else 0.0

    return {
        "id": backtest.id,
        "status": backtest.status,
        "start_date": backtest.start_date.isoformat(),
        "end_date": backtest.end_date.isoformat(),
        "simulated_date": backtest.simulated_date.isoformat(),
        "strategy": backtest.strategy_snapshot,
        "risk_level": backtest.risk_level_snapshot,
        "watchlist": backtest.watchlist_snapshot,
        "starting_capital": str(backtest.starting_capital),
        "ending_value": str(backtest.total_value),
        "total_return_pct": round(total_return_pct, 2),
        "trade_count": backtest.trades.count(),
        "created_at": backtest.created_at.isoformat(),
        "trades": [
            {
                "id": t["id"],
                "ticker": t["ticker"],
                "action": t["action"],
                "quantity": str(t["quantity"]),
                "price_at_execution": str(t["price_at_execution"]),
                "simulated_date": t["simulated_date"].isoformat(),
                "confidence": t["confidence"],
                "reasoning": t["reasoning"],
            }
            for t in trades_qs
        ],
        "chart_data": [
            {
                "date": s["date"].isoformat(),
                "value": float(s["portfolio_value"]),
            }
            for s in snapshots_qs
        ],
    }
