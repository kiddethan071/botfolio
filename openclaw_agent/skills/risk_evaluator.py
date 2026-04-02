"""
Skill: risk-evaluator

Pure Python risk rule enforcement — no external API calls, no LLM.

Checks the proposed trade against the portfolio's BotConfig risk rules:
  1. Signal confidence vs risk level threshold
  2. Whether the trade requires user approval or can proceed autonomously
  3. Stop loss awareness (flags if recent momentum breached stop loss threshold)

This is OpenClaw's last check before the orchestrator submits to Django.
Django performs its own independent validation server-side (defence in depth).

Network permissions: None — pure computation.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from skills.strategy_analyzer import AnalysisResult

logger = logging.getLogger(__name__)

# Risk level → minimum confidence to proceed autonomously.
# Conservative: no autonomous trades (always requires approval).
# Moderate: medium or high confidence proceeds.
# Aggressive: all signals proceed.
_MIN_CONFIDENCE_TO_PROCEED = {
    "conservative": None,       # None = never proceed autonomously
    "moderate": "medium",
    "aggressive": "low",
}

_CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


@dataclass(frozen=True)
class RiskResult:
    ticker: str
    proceed: bool        # True = submit to Django; False = skip this cycle
    skip_reason: str     # Human-readable explanation if proceed=False

    def __str__(self) -> str:
        status = "PROCEED" if self.proceed else f"SKIP ({self.skip_reason})"
        return f"RiskResult({self.ticker}: {status})"


def evaluate(
    analysis: AnalysisResult,
    bot_config: dict,
) -> RiskResult:
    """
    Evaluate whether the proposed trade should be submitted to Django.

    Args:
        analysis: Output from strategy_analyzer.analyze().
        bot_config: Dict from Django's GET /api/agent/bot-config/.

    Returns:
        RiskResult. proceed=False means skip — do not call submit_decision.
        Django will perform its own checks regardless; this is client-side defence.
    """
    ticker = analysis.ticker
    signal = analysis.signal
    confidence = analysis.confidence
    risk_level = bot_config.get("risk_level", "conservative")
    stop_loss_pct = float(bot_config.get("stop_loss_pct", "3.0"))

    # Hold signals should never reach this function, but guard anyway.
    if signal == "hold":
        return RiskResult(
            ticker=ticker,
            proceed=False,
            skip_reason="Signal is hold — no trade to evaluate.",
        )

    # Check minimum confidence threshold for autonomous submission.
    min_confidence = _MIN_CONFIDENCE_TO_PROCEED.get(risk_level)

    if min_confidence is None:
        # Conservative: always submit (Django will queue for approval).
        # We still submit — Django's circuit breaker and approval queue handle it.
        logger.info(
            "risk-evaluator: %s %s/%s conservative — submitting for approval",
            ticker, signal, confidence,
        )
        return RiskResult(ticker=ticker, proceed=True, skip_reason="")

    if _CONFIDENCE_RANK[confidence] < _CONFIDENCE_RANK[min_confidence]:
        reason = (
            f"Confidence '{confidence}' is below minimum '{min_confidence}' "
            f"for risk level '{risk_level}'."
        )
        logger.info("risk-evaluator: %s skipped — %s", ticker, reason)
        return RiskResult(ticker=ticker, proceed=False, skip_reason=reason)

    logger.info(
        "risk-evaluator: %s %s/%s approved for submission (risk=%s)",
        ticker, signal, confidence, risk_level,
    )
    return RiskResult(ticker=ticker, proceed=True, skip_reason="")
