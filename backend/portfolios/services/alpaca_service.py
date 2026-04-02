"""
Alpaca Paper Trading service.

THIS IS THE ONLY FILE IN THE CODEBASE THAT MAY IMPORT OR CALL THE ALPACA SDK.
No view, model, Celery task, or OpenClaw skill may import alpaca directly.

Security rules:
- Keys are decrypted inside each function and never stored beyond the call.
- Keys are never logged, never returned, never written to disk.
- ALPACA_BASE_URL is validated to be the paper endpoint on every client build.

See docs/knowledge-base/alpaca-api.md for full SDK reference.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from alpaca.common.exceptions import APIError
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestQuoteRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from users.services.key_service import decrypt_api_key

if TYPE_CHECKING:
    from users.models import User
    from portfolios.models import AgentDecision, Portfolio

logger = logging.getLogger(__name__)

_PAPER_URL = "paper-api.alpaca.markets"
_LIVE_URL = "api.alpaca.markets"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _validate_base_url() -> None:
    """
    Raise ImproperlyConfigured if ALPACA_BASE_URL points to the live trading
    endpoint. This is a hard guard — never remove or bypass this check.
    """
    base_url: str = getattr(settings, "ALPACA_BASE_URL", "")
    if not base_url:
        raise ImproperlyConfigured(
            "ALPACA_BASE_URL is not set. "
            "It must be 'https://paper-api.alpaca.markets'."
        )
    if _LIVE_URL in base_url and _PAPER_URL not in base_url:
        raise ImproperlyConfigured(
            f"ALPACA_BASE_URL is set to the live trading endpoint ({base_url}). "
            "BotFolio only supports paper trading. "
            "Set ALPACA_BASE_URL=https://paper-api.alpaca.markets."
        )


def _decrypt_user_keys(user: "User") -> tuple[str, str]:
    """
    Decrypt and return (api_key, secret_key) from the user's stored credentials.

    Raises ValueError if either key is missing — prevents the Alpaca SDK from
    silently falling back to APCA_API_KEY_ID / APCA_API_SECRET_KEY env vars,
    which would bypass the user's own keys entirely.
    """
    api_key = decrypt_api_key(user.alpaca_api_key_encrypted)
    secret_key = decrypt_api_key(user.alpaca_secret_key_encrypted)
    if not api_key or not secret_key:
        raise ValueError(
            "Alpaca API keys are not configured for this account. "
            "Please add your paper trading credentials in Settings."
        )
    return api_key, secret_key


def _get_trading_client(user: "User") -> TradingClient:
    """
    Build a paper trading client from the user's decrypted keys.
    Keys are decrypted here and exist only for the duration of this call.
    """
    _validate_base_url()
    api_key, secret_key = _decrypt_user_keys(user)
    return TradingClient(api_key, secret_key, paper=True)


def _get_data_client(user: "User") -> StockHistoricalDataClient:
    """Build a market data client from the user's decrypted keys."""
    api_key, secret_key = _decrypt_user_keys(user)
    return StockHistoricalDataClient(api_key, secret_key)


def _get_latest_price(user: "User", ticker: str) -> Decimal:
    """
    Fetch the latest quote midpoint for a ticker.
    Used for position size validation before order submission.
    """
    client = _get_data_client(user)
    request = StockLatestQuoteRequest(symbol_or_symbols=ticker)
    quotes = client.get_stock_latest_quote(request)
    quote = quotes[ticker]
    midpoint = (Decimal(str(quote.ask_price)) + Decimal(str(quote.bid_price))) / 2
    return midpoint


# ---------------------------------------------------------------------------
# Public service functions
# ---------------------------------------------------------------------------

def validate_paper_keys(api_key: str, secret_key: str) -> None:
    """
    Validate that the provided keys authenticate against the Alpaca paper
    trading endpoint. Raises ValueError if authentication fails.

    Call this before saving keys to the database.
    """
    _validate_base_url()
    try:
        client = TradingClient(api_key, secret_key, paper=True)
        client.get_account()
    except APIError as exc:
        if exc.status_code == 403:
            raise ValueError(
                "Alpaca API key authentication failed. "
                "Check that your keys are valid paper trading credentials."
            ) from exc
        raise ValueError(
            f"Alpaca API error during key validation (status {exc.status_code}): {exc}"
        ) from exc


def sync_account(portfolio: "Portfolio") -> "Portfolio":
    """
    Fetch the current account state from Alpaca and update the portfolio's
    cash and total_value fields.

    Returns the updated Portfolio instance (already saved).
    """
    user = portfolio.user
    try:
        client = _get_trading_client(user)
        account = client.get_account()
    except APIError as exc:
        logger.error(
            "Alpaca sync_account failed: portfolio_id=%s status_code=%s error=%s",
            portfolio.id, exc.status_code, exc,
        )
        if exc.status_code == 403:
            _handle_auth_error(portfolio, "sync_account")
        raise

    portfolio.current_cash = Decimal(str(account.cash))
    portfolio.total_value = Decimal(str(account.portfolio_value))
    portfolio.save(update_fields=["current_cash", "total_value", "updated_at"])
    return portfolio


def sync_positions(portfolio: "Portfolio") -> list[dict]:
    """
    Fetch all open positions from Alpaca for this portfolio's account.

    Returns a list of dicts suitable for serialization — does not write to DB.
    Position persistence is a Phase 2+ concern (requires a Position model).

    Each dict contains:
        symbol, qty, avg_entry_price, current_price, market_value,
        unrealized_pl, side
    """
    user = portfolio.user
    try:
        client = _get_trading_client(user)
        positions = client.get_all_positions()
    except APIError as exc:
        logger.error(
            "Alpaca sync_positions failed: portfolio_id=%s status_code=%s error=%s",
            portfolio.id, exc.status_code, exc,
        )
        if exc.status_code == 403:
            _handle_auth_error(portfolio, "sync_positions")
        raise

    return [
        {
            "symbol": pos.symbol,
            "qty": Decimal(str(pos.qty)),
            "avg_entry_price": Decimal(str(pos.avg_entry_price)),
            "current_price": Decimal(str(pos.current_price)),
            "market_value": Decimal(str(pos.market_value)),
            "unrealized_pl": Decimal(str(pos.unrealized_pl)),
            "side": str(pos.side.value) if hasattr(pos.side, "value") else str(pos.side),
        }
        for pos in positions
    ]


def execute_trade(portfolio: "Portfolio", decision: "AgentDecision") -> "Trade":
    """
    Validate and execute a trade decision via Alpaca paper trading.

    Pre-conditions checked before calling Alpaca:
      1. Ticker is in BotConfig.watchlist
      2. BotConfig.is_running is True (race-condition guard)
      3. Proposed position size does not exceed max_position_size_pct

    On success, creates and returns a Trade record.
    Raises ValueError for validation failures, APIError for Alpaca errors.
    """
    from portfolios.models import Trade  # local import avoids circular dependency

    config = portfolio.botconfig
    user = portfolio.user

    # --- Pre-validation ---
    if not config.is_running:
        raise ValueError("Bot is not running. Trade aborted.")

    if decision.ticker not in (config.watchlist or []):
        raise ValueError(
            f"Ticker {decision.ticker} is not in the bot watchlist. Trade aborted."
        )

    # Fetch current price for position size check
    try:
        current_price = _get_latest_price(user, decision.ticker)
    except (APIError, KeyError) as exc:
        logger.error(
            "Failed to fetch latest price for position size validation: ticker=%s error=%s",
            decision.ticker, exc,
        )
        raise ValueError(
            f"Could not fetch current price for {decision.ticker}. Trade aborted."
        ) from exc

    proposed_value = decision.quantity * current_price
    if portfolio.total_value > 0:
        proposed_pct = (proposed_value / portfolio.total_value) * 100
        if proposed_pct > config.max_position_size_pct:
            raise ValueError(
                f"Proposed position ({proposed_pct:.1f}% of portfolio) exceeds "
                f"max_position_size_pct ({config.max_position_size_pct}%). Trade aborted."
            )

    # --- Place order ---
    side = OrderSide.BUY if decision.action == "buy" else OrderSide.SELL
    order_request = MarketOrderRequest(
        symbol=decision.ticker,
        qty=float(decision.quantity),
        side=side,
        time_in_force=TimeInForce.DAY,
    )

    try:
        client = _get_trading_client(user)
        order = client.submit_order(order_request)
    except APIError as exc:
        logger.error(
            "Alpaca execute_trade failed: portfolio_id=%s ticker=%s action=%s status_code=%s error=%s",
            portfolio.id, decision.ticker, decision.action, exc.status_code, exc,
        )
        if exc.status_code == 403:
            _handle_auth_error(portfolio, "execute_trade")
        raise

    # --- Create Trade record ---
    filled_price = (
        Decimal(str(order.filled_avg_price))
        if order.filled_avg_price is not None
        else current_price
    )

    trade = Trade.objects.create(
        portfolio=portfolio,
        ticker=decision.ticker,
        action=decision.action,
        quantity=decision.quantity,
        price_at_execution=filled_price,
        executed_at=timezone.now(),
        alpaca_order_id=str(order.id),
        bot_reasoning=decision.reasoning,
        was_auto_approved=decision.was_auto_approved if hasattr(decision, "was_auto_approved") else True,
    )
    return trade


def is_market_open(portfolio: "Portfolio") -> bool:
    """
    Return True if the US stock market is currently open.

    Always call this before scheduling a bot trade cycle. If False, skip
    the cycle and log the reason so users understand why nothing happened.
    """
    user = portfolio.user
    try:
        client = _get_trading_client(user)
        clock = client.get_clock()
        return clock.is_open
    except ValueError as exc:
        # Keys not configured — fail safe, assume closed.
        logger.warning("is_market_open: keys not configured for portfolio_id=%s: %s", portfolio.id, exc)
        return False
    except APIError as exc:
        logger.error(
            "Alpaca is_market_open failed: portfolio_id=%s status_code=%s error=%s",
            portfolio.id, exc.status_code, exc,
        )
        # Fail safe: assume closed on error to avoid trading in unknown state.
        return False


_WATCHLIST_PERIODS = {
    "1D": (timedelta(days=2),  TimeFrame(5, TimeFrameUnit.Minute)),
    "1W": (timedelta(days=7),  TimeFrame.Day),
    "1M": (timedelta(days=30), TimeFrame.Day),
    "3M": (timedelta(days=90), TimeFrame.Day),
}


def get_trading_calendar(portfolio: "Portfolio", start: "date", end: "date") -> list:
    """
    Return a list of trading days (datetime.date objects) between start and end inclusive.

    Uses Alpaca's /v2/calendar endpoint — authoritative for US market holidays and
    early closes. Used by the backtest service to advance simulated_date to the
    next valid trading day.

    Args:
        portfolio: Used to obtain user's Alpaca credentials.
        start: First date to check (inclusive).
        end: Last date to check (inclusive).

    Returns:
        List of datetime.date objects for each valid trading day in the range.
        May be empty if no trading days exist in the range.
    """
    from alpaca.trading.requests import GetCalendarRequest
    from datetime import date

    client = _get_trading_client(portfolio.user)
    request = GetCalendarRequest(
        start=start.isoformat(),
        end=end.isoformat(),
    )
    calendar = client.get_calendar(request)
    return [c.date for c in calendar]


def get_watchlist_prices(portfolio: "Portfolio", period: str) -> dict:
    """
    Fetch historical price bars for every ticker in the portfolio's watchlist.

    Tickers are read exclusively from portfolio.botconfig.watchlist — this
    function never accepts arbitrary ticker input from the caller.

    period: '1D' (5-min bars, last 2 days), '1W', '1M', '3M' (daily bars)

    Returns:
        {
            "market_open": bool,
            "period": str,
            "charts": [
                {
                    "ticker": str,
                    "current_price": float | None,   # None when no bars available
                    "change_pct":    float | None,
                    "bars": [{"t": ISO-8601, "c": float}, ...]
                },
                ...
            ]
        }

    Raises ValueError for unknown period. Raises APIError on Alpaca failure.
    """
    if period not in _WATCHLIST_PERIODS:
        raise ValueError(f"Unknown period '{period}'. Use: {', '.join(_WATCHLIST_PERIODS)}")

    watchlist: list[str] = list(portfolio.botconfig.watchlist or [])
    if not watchlist:
        return {"market_open": is_market_open(portfolio), "period": period, "charts": []}

    user = portfolio.user
    delta, timeframe = _WATCHLIST_PERIODS[period]
    start = timezone.now() - delta

    client = _get_data_client(user)
    try:
        req = StockBarsRequest(
            symbol_or_symbols=watchlist,
            timeframe=timeframe,
            start=start,
        )
        bar_set = client.get_stock_bars(req)
    except APIError as exc:
        logger.error(
            "get_watchlist_prices failed: period=%s status_code=%s error=%s",
            period, exc.status_code, exc,
        )
        raise

    charts = []
    for ticker in watchlist:
        # BarSet behaves like a dict — missing ticker means no data for that symbol.
        try:
            bars = bar_set[ticker] or []
        except KeyError:
            bars = []

        if not bars:
            charts.append({"ticker": ticker, "current_price": None, "change_pct": None, "bars": []})
            continue

        first_close = float(bars[0].close)
        last_close = float(bars[-1].close)
        change_pct = round(((last_close - first_close) / first_close * 100), 2) if first_close else 0.0

        charts.append({
            "ticker": ticker,
            "current_price": round(last_close, 2),
            "change_pct": change_pct,
            "bars": [{"t": b.timestamp.isoformat(), "c": float(b.close)} for b in bars],
        })

    return {
        "market_open": is_market_open(portfolio),
        "period": period,
        "charts": charts,
    }


# ---------------------------------------------------------------------------
# Internal error helpers
# ---------------------------------------------------------------------------

def _handle_auth_error(portfolio: "Portfolio", context: str) -> None:
    """
    On a 403 from Alpaca, pause the bot and write a BotPauseLog.
    Called before re-raising the exception.
    """
    from portfolios.models import BotPauseLog

    try:
        config = portfolio.botconfig
        config.is_running = False
        config.save(update_fields=["is_running", "updated_at"])
        BotPauseLog.objects.create(
            portfolio=portfolio,
            reason=BotPauseLog.Reason.RATE_LIMIT,
            detail=f"Alpaca authentication failed during {context}. "
                   "Please verify your API keys in Settings.",
        )
    except Exception:
        # Never let secondary error handling mask the original exception.
        logger.exception("Failed to write BotPauseLog after auth error")
