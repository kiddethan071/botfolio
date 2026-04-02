from django.conf import settings
from django.db import models


class Portfolio(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="portfolios",
    )
    name = models.CharField(max_length=100)
    starting_capital = models.DecimalField(max_digits=12, decimal_places=2)
    current_cash = models.DecimalField(max_digits=12, decimal_places=2)
    total_value = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_portfolio"

    def __str__(self) -> str:
        return f"{self.user.username} — {self.name}"

    @property
    def pnl(self) -> "decimal.Decimal":
        return self.total_value - self.starting_capital


class RiskLevel(models.TextChoices):
    CONSERVATIVE = "conservative", "Conservative"
    MODERATE = "moderate", "Moderate"
    AGGRESSIVE = "aggressive", "Aggressive"


class Strategy(models.TextChoices):
    MOMENTUM = "momentum", "Momentum"
    MOVING_AVERAGE = "moving_average", "Moving Average Crossover"
    RSI = "rsi", "RSI"


# Default risk parameters — indexed by RiskLevel value.
RISK_DEFAULTS = {
    RiskLevel.CONSERVATIVE: {"max_position_size_pct": 5, "stop_loss_pct": 3},
    RiskLevel.MODERATE:     {"max_position_size_pct": 10, "stop_loss_pct": 5},
    RiskLevel.AGGRESSIVE:   {"max_position_size_pct": 20, "stop_loss_pct": 8},
}


class BotConfig(models.Model):
    portfolio = models.OneToOneField(
        Portfolio,
        on_delete=models.CASCADE,
        related_name="botconfig",
    )
    risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        default=RiskLevel.CONSERVATIVE,
    )
    strategy = models.CharField(
        max_length=20,
        choices=Strategy.choices,
        default=Strategy.RSI,
    )
    watchlist = models.JSONField(default=list)
    max_position_size_pct = models.DecimalField(max_digits=5, decimal_places=2, default=5)
    stop_loss_pct = models.DecimalField(max_digits=5, decimal_places=2, default=3)
    # How much of the portfolio the bot is allowed to trade with.
    # Defaults to portfolio.starting_capital on creation; user can lower it.
    allocated_capital = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    is_running = models.BooleanField(default=False)
    replay_mode_enabled = models.BooleanField(default=False)
    last_run_at = models.DateTimeField(null=True, blank=True)
    # bcrypt hash of the bot auth token — never store plaintext.
    token_hash = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_botconfig"

    def __str__(self) -> str:
        return f"BotConfig({self.portfolio})"


class Trade(models.Model):
    class Action(models.TextChoices):
        BUY = "buy", "Buy"
        SELL = "sell", "Sell"

    portfolio = models.ForeignKey(
        Portfolio,
        on_delete=models.CASCADE,
        related_name="trades",
    )
    ticker = models.CharField(max_length=10)
    action = models.CharField(max_length=4, choices=Action.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    price_at_execution = models.DecimalField(max_digits=12, decimal_places=4)
    executed_at = models.DateTimeField()
    alpaca_order_id = models.CharField(max_length=64)
    bot_reasoning = models.TextField()
    was_auto_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_trade"
        ordering = ["-executed_at"]

    def __str__(self) -> str:
        return f"{self.action.upper()} {self.quantity} {self.ticker} @ {self.price_at_execution}"


class AgentDecision(models.Model):
    class Action(models.TextChoices):
        BUY = "buy", "Buy"
        SELL = "sell", "Sell"

    class Confidence(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        EXPIRED = "expired", "Expired"

    portfolio = models.ForeignKey(
        Portfolio,
        on_delete=models.CASCADE,
        related_name="agent_decisions",
    )
    ticker = models.CharField(max_length=10)
    action = models.CharField(max_length=4, choices=Action.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    confidence = models.CharField(max_length=6, choices=Confidence.choices)
    reasoning = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    suggested_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_agentdecision"
        ordering = ["-suggested_at"]

    def __str__(self) -> str:
        return f"AgentDecision({self.action} {self.ticker}, {self.status})"


class BacktestStatus(models.TextChoices):
    RUNNING = "running", "Running"
    PAUSED = "paused", "Paused"
    COMPLETED = "completed", "Completed"
    STOPPED = "stopped", "Stopped"


class BacktestSpeed(models.TextChoices):
    ONE_X = "1x", "1x"
    FIVE_X = "5x", "5x"
    TEN_X = "10x", "10x"
    MAX = "max", "Max"


class Backtest(models.Model):
    portfolio = models.ForeignKey(
        Portfolio,
        on_delete=models.CASCADE,
        related_name="backtests",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    # Current position in simulated time — advances after each OpenClaw cycle.
    simulated_date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=BacktestStatus.choices,
        default=BacktestStatus.RUNNING,
    )
    # Simulated portfolio financials (updated as trades execute).
    starting_capital = models.DecimalField(max_digits=12, decimal_places=2)
    current_cash = models.DecimalField(max_digits=12, decimal_places=2)
    total_value = models.DecimalField(max_digits=12, decimal_places=2)
    # Frozen bot config snapshot — live changes don't affect a running sim.
    strategy_snapshot = models.CharField(max_length=20)
    watchlist_snapshot = models.JSONField(default=list)
    risk_level_snapshot = models.CharField(max_length=20)
    # Turbo-mode speed: controls inter-cycle delay in OpenClaw.
    speed = models.CharField(
        max_length=3,
        choices=BacktestSpeed.choices,
        default=BacktestSpeed.MAX,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_backtest"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Backtest({self.portfolio}, {self.start_date}→{self.end_date}, {self.status})"


class BacktestTrade(models.Model):
    class Action(models.TextChoices):
        BUY = "buy", "Buy"
        SELL = "sell", "Sell"

    backtest = models.ForeignKey(
        Backtest,
        on_delete=models.CASCADE,
        related_name="trades",
    )
    ticker = models.CharField(max_length=10)
    action = models.CharField(max_length=4, choices=Action.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    price_at_execution = models.DecimalField(max_digits=12, decimal_places=4)
    simulated_date = models.DateField()
    confidence = models.CharField(max_length=6)
    reasoning = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_backtesttrade"
        ordering = ["simulated_date"]

    def __str__(self) -> str:
        return f"{self.action.upper()} {self.quantity} {self.ticker} @ {self.price_at_execution} [{self.simulated_date}]"


class BacktestPortfolioSnapshot(models.Model):
    backtest = models.ForeignKey(
        Backtest,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    date = models.DateField()
    portfolio_value = models.DecimalField(max_digits=12, decimal_places=2)
    cash = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "portfolios_backtestportfoliosnapshot"
        ordering = ["date"]

    def __str__(self) -> str:
        return f"Snapshot({self.backtest_id}, {self.date}, ${self.portfolio_value})"


class BotPauseLog(models.Model):
    class Reason(models.TextChoices):
        RATE_LIMIT = "rate_limit", "Rate limit exceeded"
        POSITION_LIMIT = "position_limit", "Position size limit exceeded"
        REPEATED_TICKER = "repeated_ticker", "Repeated ticker threshold hit"

    portfolio = models.ForeignKey(
        Portfolio,
        on_delete=models.CASCADE,
        related_name="pause_logs",
    )
    reason = models.CharField(max_length=20, choices=Reason.choices)
    detail = models.TextField()
    paused_at = models.DateTimeField(auto_now_add=True)
    resumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "portfolios_botpauselog"
        ordering = ["-paused_at"]

    def __str__(self) -> str:
        return f"BotPauseLog({self.portfolio}, {self.reason})"
