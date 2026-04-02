"""
HTTP client for OpenClaw → Django communication.

This is the only file that makes HTTP calls to Django.
All requests use bot token auth. Never log the token.
"""
from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

_TIMEOUT_S = 15


class DjangoClientError(Exception):
    """Raised when Django returns an unexpected or error response."""
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CircuitBreakerTripped(DjangoClientError):
    """Raised when Django responds 429 — circuit breaker has tripped."""


class DjangoClient:
    def __init__(self, base_url: str, bot_token: str) -> None:
        self._base_url = base_url
        # Token is stored in memory only — never written to disk or logged.
        self._headers = {
            "Authorization": f"Bearer {bot_token}",
            "Content-Type": "application/json",
        }

    def get_bot_config(self) -> dict[str, Any]:
        """
        GET /api/agent/bot-config/
        Returns the active portfolio's bot configuration.
        Raises DjangoClientError on any non-200 response.
        """
        url = f"{self._base_url}/api/agent/bot-config/"
        try:
            resp = requests.get(url, headers=self._headers, timeout=_TIMEOUT_S)
        except requests.RequestException as exc:
            raise DjangoClientError(f"Network error reaching Django: {exc}") from exc

        if resp.status_code == 401:
            raise DjangoClientError("Bot token rejected by Django (401). Check OPENCLAW_BOT_TOKEN.", 401)
        if resp.status_code == 404:
            raise DjangoClientError("No active portfolio found (404). Bot may not be running.", 404)
        if not resp.ok:
            raise DjangoClientError(
                f"get_bot_config failed: HTTP {resp.status_code}", resp.status_code
            )

        return resp.json()

    def backtest_cycle_complete(self) -> dict[str, Any]:
        """
        POST /api/agent/backtest-cycle-complete/

        Signal Django that OpenClaw has finished processing all tickers for the
        current simulated trading day. Django will advance the simulated_date to
        the next Alpaca trading day and return the new state.

        Returns:
            {"simulated_date": "YYYY-MM-DD", "status": "running"|"completed"|"paused"|"stopped"}

        Raises:
            DjangoClientError: if no active backtest exists or on network error.
        """
        url = f"{self._base_url}/api/agent/backtest-cycle-complete/"
        try:
            resp = requests.post(url, headers=self._headers, timeout=_TIMEOUT_S)
        except requests.RequestException as exc:
            raise DjangoClientError(f"Network error in backtest_cycle_complete: {exc}") from exc

        if not resp.ok:
            raise DjangoClientError(
                f"backtest_cycle_complete failed: HTTP {resp.status_code}", resp.status_code
            )

        return resp.json()

    def submit_decision(
        self,
        ticker: str,
        action: str,
        quantity: float,
        confidence: str,
        reasoning: str,
        execution_price: float | None = None,
    ) -> dict[str, Any]:
        """
        POST /api/agent/submit-decision/
        Submit a trade decision. Returns {"id": int, "status": str}.

        Raises:
            CircuitBreakerTripped: if Django returns 429.
            DjangoClientError: for any other error.
        """
        url = f"{self._base_url}/api/agent/submit-decision/"
        payload = {
            "ticker": ticker,
            "action": action,
            "quantity": f"{quantity:.4f}",
            "confidence": confidence,
            "reasoning": reasoning,
        }
        if execution_price is not None:
            payload["execution_price"] = f"{execution_price:.4f}"

        try:
            resp = requests.post(
                url, json=payload, headers=self._headers, timeout=_TIMEOUT_S
            )
        except requests.RequestException as exc:
            raise DjangoClientError(f"Network error submitting decision: {exc}") from exc

        if resp.status_code == 429:
            detail = resp.json().get("detail", "circuit breaker tripped")
            raise CircuitBreakerTripped(f"Django circuit breaker: {detail}", 429)

        if resp.status_code == 400:
            raise DjangoClientError(
                f"Django rejected decision for {ticker}: {resp.json()}", 400
            )

        if resp.status_code not in (200, 201):
            raise DjangoClientError(
                f"submit_decision failed for {ticker}: HTTP {resp.status_code}", resp.status_code
            )

        result = resp.json()
        logger.info("Decision submitted: ticker=%s action=%s status=%s id=%s",
                    ticker, action, result.get("status"), result.get("id"))
        return result
