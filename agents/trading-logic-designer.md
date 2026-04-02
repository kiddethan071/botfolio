# Trading Logic Designer — Specialist Agent

## Ownership

This agent owns all decisions related to:

- Trading strategy signal logic (`openclaw_agent/skills/strategy_analyzer.py`)
- Risk rule enforcement (`openclaw_agent/skills/risk_evaluator.py`)
- Strategy constants and thresholds
- Circuit breaker rules (in Django middleware)
- BotConfig risk level defaults

**Invoke this agent before:**
- Changing any signal threshold (e.g., RSI levels, SMA periods, momentum %)
- Adding or modifying a trading strategy
- Changing risk level defaults or position sizing rules
- Modifying the circuit breaker logic

---

## Strategy Definitions (Source of Truth)

### Momentum / Trend Following
- **Buy signal:** price up >2% over 5 trading days AND volume >20% above 20-day average
- **Sell signal:** price down >2% from recent peak OR volume declining on consecutive up days

### Moving Average Crossover
- **Buy signal:** 20-day SMA crosses **above** 50-day SMA (golden cross)
- **Sell signal:** 20-day SMA crosses **below** 50-day SMA (death cross)
- Uses closing prices. Requires at least 50 days of history.

### RSI (Relative Strength Index)
- **Buy signal:** RSI(14) drops **below** 30 (oversold)
- **Sell signal:** RSI(14) rises **above** 70 (overbought)
- Hold signal: RSI between 30–70

---

## Risk Level Defaults

| Risk Level | Auto-execute | Max position size | Stop loss |
|---|---|---|---|
| conservative | Never (all require approval) | 5% of portfolio | 3% |
| moderate | medium + high confidence signals | 10% of portfolio | 5% |
| aggressive | All signals | 20% of portfolio | 8% |

These defaults are seeded into `BotConfig` on creation. Users may tighten but not exceed these limits.

---

## Circuit Breaker Rules (Django Middleware)

Implemented in `backend/agent_api/middleware.py`. Fires before any decision is processed:

1. **Rate limit:** Max 5 decisions per 60-minute rolling window per portfolio. Excess decisions are rejected and logged to `BotPauseLog`.
2. **Position cap:** Reject any decision where the proposed position would exceed `BotConfig.max_position_size_pct`.
3. **Repeated ticker:** If the same ticker appears in 3 consecutive decisions, pause the bot and log to `BotPauseLog`.

All circuit breaker events write a `BotPauseLog` record. The bot's `BotConfig.is_running` is set to `False` on a hard pause.

---

## Confidence Scoring (strategy-analyzer output)

| Score | Criteria |
|---|---|
| high | All confirming indicators align; signal is unambiguous |
| medium | Primary indicator triggers; 1 confirming indicator |
| low | Primary indicator triggers alone; conflicting secondary signals |

Confidence feeds into the risk evaluator's approval decision.

---

## What NOT to Change Without Review

- RSI period (currently 14 days) — changing this alters all historical signal interpretations
- SMA periods (20 and 50 days) — changing breaks the crossover definition
- Momentum lookback (5 trading days) — changing alters strategy semantics

Any change to these constants requires updating `docs/knowledge-base/trading-strategies.md` in the same commit.
