"""
OpenClaw configuration — loaded once at startup from environment variables.
Never log any field from this dataclass.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    django_base_url: str
    bot_token: str            # NEVER log this
    trade_notional_usd: float
    run_interval_minutes: int
    # Credentials are no longer loaded from env vars at startup.
    # They are delivered per-cycle by Django's /api/agent/bot-config/ response,
    # decrypted from the user's encrypted DB fields.

    def __repr__(self) -> str:
        # Override to prevent accidental secret leakage in logs.
        return (
            f"Config(django_base_url={self.django_base_url!r}, "
            f"trade_notional_usd={self.trade_notional_usd}, "
            f"run_interval_minutes={self.run_interval_minutes}, "
            f"<secrets redacted>)"
        )


def load_config() -> Config:
    """Load and validate config from environment. Raises on any missing required var."""
    missing = []
    required = ["DJANGO_BASE_URL", "OPENCLAW_BOT_TOKEN"]
    for key in required:
        if not os.environ.get(key):
            missing.append(key)
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}"
        )

    return Config(
        django_base_url=os.environ["DJANGO_BASE_URL"].rstrip("/"),
        bot_token=os.environ["OPENCLAW_BOT_TOKEN"],
        trade_notional_usd=float(os.environ.get("TRADE_NOTIONAL_USD", "1000.0")),
        run_interval_minutes=int(os.environ.get("RUN_INTERVAL_MINUTES", "15")),
    )
