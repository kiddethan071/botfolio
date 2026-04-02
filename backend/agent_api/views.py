"""
Internal API endpoints consumed exclusively by the OpenClaw agent.
All endpoints require bot token authentication (not user JWT).

Circuit breaker logic is enforced here before any decision is recorded.
"""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from portfolios.models import AgentDecision, Backtest, BacktestStatus, BotConfig, BotPauseLog, Portfolio
from portfolios.services.alpaca_service import is_market_open
from portfolios.services.backtest_service import (
    advance_backtest,
    get_active_backtest,
    record_backtest_trade,
)
from portfolios.services.portfolio_service import get_active_portfolio
from portfolios.tasks import execute_approved_trade, notify_activity

from .authentication import BotTokenAuthentication
from .serializers import BotConfigReadSerializer, SubmitDecisionSerializer


class BotConfigView(APIView):
    """GET /api/agent/bot-config/ — OpenClaw polls this to read its configuration."""
    authentication_classes = [BotTokenAuthentication]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        serializer = BotConfigReadSerializer(portfolio.botconfig, context={"user": request.user})
        data = dict(serializer.data)

        active_backtest = get_active_backtest(portfolio)
        if active_backtest:
            # Inject frozen config so live changes don't affect the running sim.
            # market_open is always True for backtests — historical data is
            # always available regardless of current market status.
            data["is_backtest"] = True
            data["backtest_status"] = active_backtest.status
            data["simulated_date"] = active_backtest.simulated_date.isoformat()
            data["backtest_speed"] = active_backtest.speed
            data["strategy"] = active_backtest.strategy_snapshot
            data["watchlist"] = active_backtest.watchlist_snapshot
            data["risk_level"] = active_backtest.risk_level_snapshot
            data["market_open"] = True
        else:
            data["is_backtest"] = False
            data["backtest_status"] = None
            data["simulated_date"] = None
            data["market_open"] = is_market_open(portfolio)

        return Response(data)


class SubmitDecisionView(APIView):
    """POST /api/agent/submit-decision/ — OpenClaw posts trade decisions here."""
    authentication_classes = [BotTokenAuthentication]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)

        serializer = SubmitDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # --- Backtest routing (checked before circuit breaker) ---
        active_backtest = get_active_backtest(portfolio)
        if active_backtest and active_backtest.status == BacktestStatus.RUNNING:
            if data["ticker"] not in (active_backtest.watchlist_snapshot or []):
                return Response(
                    {"detail": f"Ticker {data['ticker']} is not in backtest watchlist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            execution_price = data.get("execution_price")
            if not execution_price:
                return Response(
                    {"detail": "execution_price is required for backtest submissions."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            trade = record_backtest_trade(
                backtest=active_backtest,
                ticker=data["ticker"],
                action=data["action"],
                quantity=data["quantity"],
                price=execution_price,
                confidence=data["confidence"],
                reasoning=data["reasoning"],
            )
            notify_activity.delay(
                portfolio.id,
                "trade",
                f"[SIM] {data['action'].upper()} {data['quantity']} {data['ticker']} "
                f"@ ${float(execution_price):.2f} · {active_backtest.simulated_date}",
            )
            return Response({"id": trade.id, "status": "executed"}, status=status.HTTP_201_CREATED)

        # --- Circuit breaker checks (live trading only) ---
        pause_reason = self._check_circuit_breaker(portfolio, data["ticker"])
        if pause_reason:
            return Response(
                {"detail": f"Circuit breaker triggered: {pause_reason}"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # --- Ticker must be in watchlist ---
        config = portfolio.botconfig
        if data["ticker"] not in (config.watchlist or []):
            return Response(
                {"detail": f"Ticker {data['ticker']} is not in the bot watchlist."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # --- Create the AgentDecision record ---
        initial_status = self._determine_initial_status(config, data["confidence"])
        decision = AgentDecision.objects.create(
            portfolio=portfolio,
            ticker=data["ticker"],
            action=data["action"],
            quantity=data["quantity"],
            confidence=data["confidence"],
            reasoning=data["reasoning"],
            status=initial_status,
        )

        if initial_status == AgentDecision.Status.APPROVED:
            decision.resolved_at = timezone.now()
            decision.save(update_fields=["resolved_at"])
            execute_approved_trade.delay(decision.id)
        else:
            # Pending — notify the user a decision is waiting for review.
            notify_activity.delay(
                portfolio.id,
                "decision",
                f"New decision queued for review: {data['action'].upper()} {data['quantity']} "
                f"{data['ticker']} (confidence: {data['confidence']})",
                extra={
                    "ticker": data["ticker"],
                    "action": data["action"],
                    "decision_id": decision.id,
                    "confidence": data["confidence"],
                },
            )

        return Response(
            {"id": decision.id, "status": decision.status},
            status=status.HTTP_201_CREATED,
        )

    def _determine_initial_status(self, config: BotConfig, confidence: str) -> str:
        """
        Apply risk level rules to decide whether to auto-approve or queue for review.
        """
        from portfolios.models import RiskLevel

        if config.risk_level == RiskLevel.CONSERVATIVE:
            return AgentDecision.Status.PENDING

        if config.risk_level == RiskLevel.MODERATE:
            if confidence in (AgentDecision.Confidence.MEDIUM, AgentDecision.Confidence.HIGH):
                return AgentDecision.Status.APPROVED
            return AgentDecision.Status.PENDING

        # Aggressive: auto-approve everything.
        return AgentDecision.Status.APPROVED

    def _check_circuit_breaker(self, portfolio: Portfolio, ticker: str) -> str | None:
        """
        Enforce circuit breaker rules. Returns a reason string if tripped, else None.
        Pauses the bot and writes BotPauseLog on a trip.
        """
        max_per_hour: int = getattr(settings, "BOT_MAX_DECISIONS_PER_HOUR", 5)
        repeated_threshold: int = getattr(settings, "BOT_REPEATED_TICKER_THRESHOLD", 3)

        one_hour_ago = timezone.now() - timedelta(hours=1)

        # Rule 1: rate limit
        recent_count = AgentDecision.objects.filter(
            portfolio=portfolio,
            suggested_at__gte=one_hour_ago,
        ).count()
        if recent_count >= max_per_hour:
            self._pause_bot(portfolio, BotPauseLog.Reason.RATE_LIMIT,
                            f"{recent_count} decisions submitted in the past hour (max {max_per_hour}).")
            return "rate limit"

        # Rule 2: repeated ticker
        recent_decisions = list(
            AgentDecision.objects.filter(portfolio=portfolio)
            .order_by("-suggested_at")
            .values_list("ticker", flat=True)[:repeated_threshold]
        )
        if len(recent_decisions) == repeated_threshold and all(t == ticker for t in recent_decisions):
            self._pause_bot(portfolio, BotPauseLog.Reason.REPEATED_TICKER,
                            f"Ticker {ticker} appeared in {repeated_threshold} consecutive decisions.")
            return "repeated ticker"

        return None

    def _pause_bot(self, portfolio: Portfolio, reason: str, detail: str) -> None:
        config = portfolio.botconfig
        config.is_running = False
        config.save(update_fields=["is_running", "updated_at"])
        BotPauseLog.objects.create(portfolio=portfolio, reason=reason, detail=detail)


class BacktestCycleCompleteView(APIView):
    """
    POST /api/agent/backtest-cycle-complete/

    Called by OpenClaw after processing all tickers for one simulated trading day.
    Advances the simulated_date to the next Alpaca trading day (skipping weekends
    and holidays via the Alpaca calendar API).

    Returns the new simulated_date and backtest status so OpenClaw knows whether
    to continue immediately (turbo mode) or stop cycling.
    """
    authentication_classes = [BotTokenAuthentication]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)

        active_backtest = get_active_backtest(portfolio)
        if active_backtest is None:
            return Response({"detail": "No active backtest."}, status=status.HTTP_404_NOT_FOUND)

        if active_backtest.status != BacktestStatus.RUNNING:
            # Paused or already completed — return current state without advancing.
            return Response({
                "simulated_date": active_backtest.simulated_date.isoformat(),
                "status": active_backtest.status,
            })

        notify_activity.delay(
            portfolio.id,
            "info",
            f"[SIM] {active_backtest.simulated_date} complete",
        )

        advance_backtest(active_backtest)
        active_backtest.refresh_from_db()

        return Response({
            "simulated_date": active_backtest.simulated_date.isoformat(),
            "status": active_backtest.status,
        })
