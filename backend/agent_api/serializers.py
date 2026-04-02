from decimal import Decimal

from rest_framework import serializers

from portfolios.models import AgentDecision
from users.services.key_service import decrypt_api_key


class SubmitDecisionSerializer(serializers.Serializer):
    """
    Payload that OpenClaw POSTs to /api/agent/submit-decision/.
    All fields are validated server-side — do not trust OpenClaw input.

    execution_price is optional and only sent during backtest mode.
    It carries the historical closing price that OpenClaw fetched for the
    simulated date, so Django can record it in BacktestTrade without a
    second Alpaca call.
    """
    ticker = serializers.CharField(max_length=10)
    action = serializers.ChoiceField(choices=AgentDecision.Action.choices)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal("0.0001"))
    confidence = serializers.ChoiceField(choices=AgentDecision.Confidence.choices)
    reasoning = serializers.CharField(max_length=2000)
    execution_price = serializers.DecimalField(
        max_digits=12, decimal_places=4,
        min_value=Decimal("0.0001"),
        required=False,
        allow_null=True,
    )

    def validate_ticker(self, value: str) -> str:
        return value.upper().strip()


class BotConfigReadSerializer(serializers.Serializer):
    """
    BotConfig payload sent to OpenClaw when it polls for its config.

    Includes decrypted user credentials so OpenClaw never reads from environment
    variables — all credentials flow through the user's DB-stored encrypted keys.
    Transmission is over the internal Docker network only (never exposed externally).
    Keys are decrypted here and exist only in transit; OpenClaw uses them
    immediately per-cycle and does not persist them.
    """
    portfolio_id = serializers.IntegerField(source="portfolio.id")
    risk_level = serializers.CharField()
    strategy = serializers.CharField()
    watchlist = serializers.ListField(child=serializers.CharField())
    max_position_size_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    stop_loss_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    allocated_capital = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True
    )
    # Decrypted credentials — passed over internal Docker network only.
    # OpenClaw uses these per-cycle; env vars are no longer required.
    alpaca_api_key = serializers.SerializerMethodField()
    alpaca_secret_key = serializers.SerializerMethodField()
    anthropic_api_key = serializers.SerializerMethodField()

    def _user(self):
        return self.context["user"]

    def get_alpaca_api_key(self, obj) -> str:
        return decrypt_api_key(self._user().alpaca_api_key_encrypted)

    def get_alpaca_secret_key(self, obj) -> str:
        return decrypt_api_key(self._user().alpaca_secret_key_encrypted)

    def get_anthropic_api_key(self, obj) -> str:
        return decrypt_api_key(self._user().claude_api_key_encrypted)
