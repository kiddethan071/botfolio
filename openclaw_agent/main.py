"""
OpenClaw agent entry point.

Runs a trading cycle every N minutes (default 15). Each cycle:
  1. Calls trade_orchestrator.run() which fetches the authoritative market status
     from Django (via Alpaca's clock API) and skips if the market is closed.
  2. Chains all four skills for each watchlist ticker.
  3. Logs the outcome.

The bot token is loaded once from environment at startup.
API keys and market status are fetched from Django per-cycle — never from env vars.
"""
from __future__ import annotations

import logging
import sys
import time

from config import Config, load_config
from django_client import DjangoClient, DjangoClientError
from skills import trade_orchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("openclaw.main")


def run_cycle(
    django_client: DjangoClient,
    config: Config,
) -> tuple[bool, float]:
    """
    Execute one full trading cycle.

    Returns (backtest_running, cycle_delay_s):
      - backtest_running: True if a backtest cycle completed and more simulated
        days remain — signals main loop to fire the next cycle immediately.
      - cycle_delay_s: inter-cycle delay in seconds derived from backtest speed
        (0.0 = Max / no additional delay, 0.5 = 10x, 1.5 = 5x, 5.0 = 1x).
    Returns (False, 0.0) on any error so the caller falls back to the scheduler.
    """
    logger.info("Starting trading cycle.")
    try:
        result = trade_orchestrator.run(
            django_client=django_client,
            trade_notional_usd=config.trade_notional_usd,
        )
        logger.info(
            "Cycle complete: submitted=%d skipped=%d errors=%d",
            result.submitted_count,
            result.skipped_count,
            result.error_count,
        )
        return result.backtest_running, result.backtest_cycle_delay_s
    except DjangoClientError as exc:
        # Bot config fetch failed — log and wait for next tick.
        logger.error("Cycle aborted: could not reach Django (%s)", exc)
        return False, 0.0
    except Exception as exc:
        logger.exception("Unexpected error in trading cycle: %s", exc)
        return False, 0.0


def wait_for_django(django_client: DjangoClient, retries: int = 10, delay_s: int = 6) -> None:
    """
    Block until Django's agent endpoint responds, or raise after retries.
    Handles container startup ordering — Django may take a few seconds to boot.
    """
    import requests

    for attempt in range(1, retries + 1):
        try:
            django_client.get_bot_config()
            logger.info("Django is ready.")
            return
        except DjangoClientError as exc:
            if exc.status_code in (401, 404):
                # Django is up but token/portfolio issue — proceed anyway.
                logger.info("Django responded (%s) — considered ready.", exc.status_code)
                return
            logger.warning(
                "Django not ready yet (attempt %d/%d): %s", attempt, retries, exc
            )
        except Exception as exc:
            logger.warning(
                "Django not ready yet (attempt %d/%d): %s", attempt, retries, exc
            )
        time.sleep(delay_s)

    raise RuntimeError(
        f"Django did not become ready after {retries} attempts. "
        "Check DJANGO_BASE_URL and that the django container is running."
    )


def main() -> None:
    logger.info("OpenClaw agent starting.")

    try:
        config = load_config()
    except EnvironmentError as exc:
        logger.critical("Configuration error: %s", exc)
        sys.exit(1)

    logger.info("Config loaded: %s", config)  # __repr__ redacts secrets

    django_client = DjangoClient(
        base_url=config.django_base_url,
        bot_token=config.bot_token,
    )

    # Wait for Django to be ready before scheduling cycles.
    try:
        wait_for_django(django_client)
    except RuntimeError as exc:
        logger.critical(str(exc))
        sys.exit(1)

    interval = config.run_interval_minutes
    interval_s = interval * 60
    logger.info("Trading cycle interval: %d minutes.", interval)

    # Run once immediately on startup, then manage timing manually.
    # We do NOT use the schedule library here because schedule.do() discards
    # the return value of run_cycle — backtest_turbo would never be updated
    # from a scheduler-triggered call, so the turbo loop could never engage.
    last_run_at = time.monotonic()
    backtest_turbo, cycle_delay = run_cycle(django_client, config)

    while True:
        if backtest_turbo:
            # Backtest turbo mode: fire cycles immediately, applying the
            # speed-controlled delay between each. cycle_delay is derived
            # from the backtest speed setting (0.0=Max, 0.5=10x, 1.5=5x, 5.0=1x).
            if cycle_delay > 0:
                time.sleep(cycle_delay)
            last_run_at = time.monotonic()
            backtest_turbo, cycle_delay = run_cycle(django_client, config)
        else:
            if time.monotonic() - last_run_at >= interval_s:
                last_run_at = time.monotonic()
                backtest_turbo, cycle_delay = run_cycle(django_client, config)
            else:
                time.sleep(30)


if __name__ == "__main__":
    main()
