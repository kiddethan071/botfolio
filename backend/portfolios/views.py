from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AgentDecision, Backtest, Trade
from .serializers import (
    AgentDecisionSerializer,
    BacktestSerializer,
    BacktestSetSpeedSerializer,
    BacktestStartSerializer,
    BotConfigSerializer,
    PortfolioCreateSerializer,
    PortfolioSerializer,
    TradeSerializer,
)
from .services.alpaca_service import get_watchlist_prices, is_market_open, sync_account, sync_positions
from .services.backtest_service import (
    get_active_backtest,
    get_backtest_results,
    pause_backtest,
    resume_backtest,
    start_backtest,
    stop_backtest,
)
from .services.portfolio_service import (
    approve_decision,
    create_portfolio,
    get_active_portfolio,
    get_pending_decisions,
    reject_decision,
    start_bot,
    stop_bot,
    update_bot_config,
)
from .tasks import execute_approved_trade, notify_activity


def _build_chart_data(portfolio) -> list[dict]:
    """
    Build a time-series of portfolio value from trade history plus the most
    recent Alpaca sync. Start at starting_capital; each BUY decreases cash,
    each SELL increases it. A final point at portfolio.updated_at reflects the
    current total_value from the last sync, ensuring the chart advances even
    when no trades have occurred.
    Returns a list of {date, value} dicts sorted by date, suitable for recharts.
    """
    trades = (
        Trade.objects.filter(portfolio=portfolio)
        .order_by("executed_at")
        .values("action", "quantity", "price_at_execution", "executed_at")
    )
    value = float(portfolio.starting_capital)
    data = [{"date": portfolio.created_at.date().isoformat(), "value": round(value, 2)}]
    for t in trades:
        cost = float(t["quantity"]) * float(t["price_at_execution"])
        value += cost if t["action"] == "sell" else -cost
        data.append({
            "date": t["executed_at"].date().isoformat(),
            "value": round(value, 2),
        })

    # Always append the current synced portfolio value as the final point.
    # sync_account() writes total_value and bumps updated_at, so this point
    # advances each time the user hits Sync or a Celery sync runs.
    synced_date = portfolio.updated_at.date().isoformat()
    synced_value = round(float(portfolio.total_value), 2)
    if data[-1]["date"] != synced_date or data[-1]["value"] != synced_value:
        data.append({"date": synced_date, "value": synced_value})

    return data


class PortfolioView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        return Response(PortfolioSerializer(portfolio).data)

    def post(self, request: Request) -> Response:
        serializer = PortfolioCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        portfolio = create_portfolio(
            user=request.user,
            name=serializer.validated_data["name"],
            starting_capital=serializer.validated_data["starting_capital"],
        )
        return Response(PortfolioSerializer(portfolio).data, status=status.HTTP_201_CREATED)


class PortfolioChartView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        return Response(_build_chart_data(portfolio))


class PortfolioPositionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            positions = sync_positions(portfolio)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(positions)


class PortfolioSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            sync_account(portfolio)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(PortfolioSerializer(portfolio).data)


class WatchlistPricesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)

        period = request.query_params.get("period", "1D")
        if period not in ("1D", "1W", "1M", "3M"):
            return Response(
                {"detail": "Invalid period. Accepted values: 1D, 1W, 1M, 3M."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            data = get_watchlist_prices(portfolio, period)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(data)


class MarketStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"market_open": is_market_open(portfolio)})


class BotConfigView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_portfolio_or_404(self, request: Request):
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return None, Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        return portfolio, None

    def get(self, request: Request) -> Response:
        portfolio, err = self._get_portfolio_or_404(request)
        if err:
            return err
        return Response(BotConfigSerializer(portfolio.botconfig).data)

    def put(self, request: Request) -> Response:
        portfolio, err = self._get_portfolio_or_404(request)
        if err:
            return err
        serializer = BotConfigSerializer(portfolio.botconfig, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        config = update_bot_config(portfolio, serializer.validated_data)
        return Response(BotConfigSerializer(config).data)


class BotStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            config = start_bot(portfolio)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BotConfigSerializer(config).data)


class BotStopView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        config = stop_bot(portfolio)
        return Response(BotConfigSerializer(config).data)


class TradeHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        from rest_framework.pagination import PageNumberPagination

        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        trades = Trade.objects.filter(portfolio=portfolio).order_by("-executed_at")
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(trades, request)
        serializer = TradeSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class PendingDecisionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        decisions = get_pending_decisions(portfolio)
        return Response(AgentDecisionSerializer(decisions, many=True).data)


class DecisionApproveView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_decision(self, request: Request, pk: int):
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return None, Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            decision = AgentDecision.objects.get(pk=pk, portfolio=portfolio)
        except AgentDecision.DoesNotExist:
            return None, Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return decision, None

    def post(self, request: Request, pk: int) -> Response:
        decision, err = self._get_decision(request, pk)
        if err:
            return err
        try:
            decision = approve_decision(decision)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        execute_approved_trade.delay(decision.id)
        notify_activity.delay(
            decision.portfolio_id,
            "decision",
            f"Decision approved: {decision.action.upper()} {decision.quantity} {decision.ticker}",
        )
        return Response(AgentDecisionSerializer(decision).data)


class DecisionRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            decision = AgentDecision.objects.get(pk=pk, portfolio=portfolio)
        except AgentDecision.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            decision = reject_decision(decision)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        notify_activity.delay(
            decision.portfolio_id,
            "info",
            f"Decision rejected: {decision.action.upper()} {decision.quantity} {decision.ticker}",
        )
        return Response(AgentDecisionSerializer(decision).data)


# ---------------------------------------------------------------------------
# Backtest (Bot Replay) views
# ---------------------------------------------------------------------------

class BacktestListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtests = Backtest.objects.filter(portfolio=portfolio).order_by("-created_at")
        return Response(BacktestSerializer(backtests, many=True).data)


class BacktestStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        serializer = BacktestStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            backtest = start_backtest(
                portfolio,
                serializer.validated_data["start_date"],
                serializer.validated_data["end_date"],
                speed=serializer.validated_data.get("speed", "max"),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        notify_activity.delay(
            portfolio.id, "info",
            f"[SIM] Bot Replay started: {backtest.start_date} → {backtest.end_date}",
        )
        return Response(BacktestSerializer(backtest).data, status=status.HTTP_201_CREATED)


class BacktestActiveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtest = get_active_backtest(portfolio)
        if backtest is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(BacktestSerializer(backtest).data)


class BacktestPauseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtest = get_active_backtest(portfolio)
        if backtest is None:
            return Response({"detail": "No active backtest."}, status=status.HTTP_404_NOT_FOUND)
        try:
            backtest = pause_backtest(backtest)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        notify_activity.delay(portfolio.id, "info", "[SIM] Bot Replay paused.")
        return Response(BacktestSerializer(backtest).data)


class BacktestResumeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtest = get_active_backtest(portfolio)
        if backtest is None:
            return Response({"detail": "No active backtest."}, status=status.HTTP_404_NOT_FOUND)
        try:
            backtest = resume_backtest(backtest)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        notify_activity.delay(portfolio.id, "info", "[SIM] Bot Replay resumed.")
        return Response(BacktestSerializer(backtest).data)


class BacktestStopView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtest = get_active_backtest(portfolio)
        if backtest is None:
            return Response({"detail": "No active backtest."}, status=status.HTTP_404_NOT_FOUND)
        try:
            backtest = stop_backtest(backtest)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        notify_activity.delay(portfolio.id, "info", "[SIM] Bot Replay stopped.")
        return Response(BacktestSerializer(backtest).data)


class BacktestSetSpeedView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        backtest = get_active_backtest(portfolio)
        if backtest is None:
            return Response({"detail": "No active backtest."}, status=status.HTTP_404_NOT_FOUND)
        serializer = BacktestSetSpeedSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        backtest.speed = serializer.validated_data["speed"]
        backtest.save(update_fields=["speed", "updated_at"])
        return Response(BacktestSerializer(backtest).data)


class BacktestResultsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request, pk: int) -> Response:
        portfolio = get_active_portfolio(request.user)
        if portfolio is None:
            return Response({"detail": "No active portfolio."}, status=status.HTTP_404_NOT_FOUND)
        try:
            backtest = Backtest.objects.get(pk=pk, portfolio=portfolio)
        except Backtest.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(get_backtest_results(backtest))
