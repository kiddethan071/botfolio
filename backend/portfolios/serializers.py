from decimal import Decimal

from rest_framework import serializers

from .models import AgentDecision, Backtest, BacktestSpeed, BotConfig, Portfolio, Trade


class BotConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = BotConfig
        fields = [
            "id", "risk_level", "strategy", "watchlist",
            "max_position_size_pct", "stop_loss_pct", "allocated_capital",
            "is_running", "replay_mode_enabled", "last_run_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_running", "last_run_at", "created_at", "updated_at"]


class PortfolioSerializer(serializers.ModelSerializer):
    botconfig = BotConfigSerializer(read_only=True)
    pnl = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Portfolio
        fields = [
            "id", "name", "starting_capital", "current_cash",
            "total_value", "pnl", "is_active", "botconfig",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "current_cash", "total_value", "pnl", "is_active", "created_at", "updated_at"]


class PortfolioCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    starting_capital = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("1"))


class TradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trade
        fields = [
            "id", "ticker", "action", "quantity", "price_at_execution",
            "executed_at", "alpaca_order_id", "bot_reasoning",
            "was_auto_approved", "created_at",
        ]
        read_only_fields = fields


class AgentDecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentDecision
        fields = [
            "id", "ticker", "action", "quantity", "confidence",
            "reasoning", "status", "suggested_at", "resolved_at",
        ]
        read_only_fields = fields


class BacktestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Backtest
        fields = [
            "id", "start_date", "end_date", "simulated_date", "status", "speed",
            "starting_capital", "current_cash", "total_value",
            "strategy_snapshot", "watchlist_snapshot", "risk_level_snapshot",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "start_date", "end_date", "simulated_date", "status",
            "starting_capital", "current_cash", "total_value",
            "strategy_snapshot", "watchlist_snapshot", "risk_level_snapshot",
            "created_at", "updated_at",
        ]


class BacktestStartSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    speed = serializers.ChoiceField(
        choices=BacktestSpeed.choices,
        default=BacktestSpeed.MAX,
        required=False,
    )

    def validate(self, data):
        if data["start_date"] >= data["end_date"]:
            raise serializers.ValidationError("start_date must be before end_date.")
        return data


class BacktestSetSpeedSerializer(serializers.Serializer):
    speed = serializers.ChoiceField(choices=BacktestSpeed.choices)
