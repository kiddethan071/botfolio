from django.urls import path

from .views import BacktestCycleCompleteView, BotConfigView, SubmitDecisionView

urlpatterns = [
    path("bot-config/", BotConfigView.as_view(), name="agent-bot-config"),
    path("submit-decision/", SubmitDecisionView.as_view(), name="agent-submit-decision"),
    path("backtest-cycle-complete/", BacktestCycleCompleteView.as_view(), name="agent-backtest-cycle-complete"),
]
