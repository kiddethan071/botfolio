from django.contrib import admin

from .models import AgentDecision, BotConfig, BotPauseLog, Portfolio, Trade


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ["user", "name", "total_value", "is_active", "created_at"]
    list_filter = ["is_active"]
    raw_id_fields = ["user"]


@admin.register(BotConfig)
class BotConfigAdmin(admin.ModelAdmin):
    list_display = ["portfolio", "risk_level", "strategy", "is_running", "last_run_at"]
    list_filter = ["risk_level", "strategy", "is_running"]


@admin.register(Trade)
class TradeAdmin(admin.ModelAdmin):
    list_display = ["portfolio", "ticker", "action", "quantity", "price_at_execution", "executed_at"]
    list_filter = ["action"]
    raw_id_fields = ["portfolio"]


@admin.register(AgentDecision)
class AgentDecisionAdmin(admin.ModelAdmin):
    list_display = ["portfolio", "ticker", "action", "confidence", "status", "suggested_at"]
    list_filter = ["status", "action", "confidence"]
    raw_id_fields = ["portfolio"]


@admin.register(BotPauseLog)
class BotPauseLogAdmin(admin.ModelAdmin):
    list_display = ["portfolio", "reason", "paused_at", "resumed_at"]
    list_filter = ["reason"]
    raw_id_fields = ["portfolio"]
