# Backtest Engine (Bot Replay) — Knowledge Base

> Read this before modifying any backtest-related code.
> Bot Replay runs OpenClaw against historical Alpaca data — no live Alpaca orders are placed.

---

## What It Is

Bot Replay is a simulation mode where OpenClaw makes real AI decisions using its
full strategy stack (market data → strategy analysis → risk evaluation), but against
historical Alpaca data for a past date range. One simulated trading day per OpenClaw
cycle. All decisions are stored as `BacktestTrade` records, never as `Trade` records.

---

## Architecture

```
User picks date range
       ↓
POST /api/backtest/start/
       ↓
Django creates Backtest record (status=running, simulated_date=start_date)
       ↓
OpenClaw polls GET /api/agent/bot-config/
  → receives is_backtest=true, simulated_date="YYYY-MM-DD"
  → market_open is always true (historical data available any time)
  → strategy/watchlist/risk_level from frozen snapshot, not live config
       ↓
For each ticker: market_data.fetch_historical(..., as_of_date=simulated_date)
       ↓
strategy_analyzer → risk_evaluator → submit_decision (includes execution_price)
       ↓
POST /api/agent/submit-decision/ → BacktestCycleRouter → BacktestTrade
       ↓
After all tickers: POST /api/agent/backtest-cycle-complete/
       ↓
Django: advance_backtest() → Alpaca calendar → next trading day
  → status=completed if next day > end_date
       ↓
Response: {simulated_date, status}
  → if status=running: OpenClaw immediately starts next cycle (turbo mode)
  → if status=completed/stopped/paused: OpenClaw returns to 15-min scheduler
```

---

## Models

All in `portfolios/models.py`:

### `Backtest`

| Field | Notes |
|---|---|
| `portfolio` FK | Owner |
| `start_date`, `end_date` | Requested date range |
| `simulated_date` | Current position in simulated time |
| `status` | `running | paused | completed | stopped` |
| `starting_capital`, `current_cash`, `total_value` | Sim financials (updated as trades record) |
| `strategy_snapshot`, `watchlist_snapshot`, `risk_level_snapshot` | Frozen config at sim start |

### `BacktestTrade`

One row per simulated trade decision. Fields mirror `Trade` except no `alpaca_order_id`
(no real orders placed). `simulated_date` records which day the trade occurred in the sim.

### `BacktestPortfolioSnapshot`

One row per simulated day. Stores `portfolio_value` and `cash` at end of day.
Drives the replay chart.

---

## Service Functions (`portfolios/services/backtest_service.py`)

| Function | Description |
|---|---|
| `get_active_backtest(portfolio)` | Returns running or paused backtest, or None |
| `start_backtest(portfolio, start_date, end_date)` | Validates + creates Backtest, takes initial snapshot |
| `pause_backtest(backtest)` | Marks paused |
| `resume_backtest(backtest)` | Marks running |
| `stop_backtest(backtest)` | Marks stopped |
| `record_backtest_trade(backtest, ...)` | Creates BacktestTrade, updates cash/total_value |
| `advance_backtest(backtest)` | Snapshots current day, advances to next trading day via Alpaca calendar |
| `take_portfolio_snapshot(backtest)` | Records daily snapshot (idempotent) |
| `get_backtest_results(backtest)` | Returns full results dict (trades, chart_data, summary) |

`advance_backtest` uses `alpaca_service.get_trading_calendar()` to skip weekends and
holidays. Falls back to `current_date + 1 day` if the calendar call fails.

---

## Agent API Changes

### `GET /api/agent/bot-config/`

When a backtest is active, extra fields are injected:

```json
{
  "is_backtest": true,
  "backtest_status": "running",
  "simulated_date": "2024-03-15",
  "strategy": "rsi",
  "watchlist": ["AAPL", "TSLA"],
  "risk_level": "moderate",
  "market_open": true
}
```

`strategy`, `watchlist`, `risk_level` are from the frozen snapshot — live config
changes do not affect a running simulation.

`market_open` is always `true` for backtests — historical Alpaca data is available
regardless of current market status.

### `POST /api/agent/submit-decision/`

When `is_backtest` is active, the request **must** include `execution_price` (the
historical price OpenClaw fetched for the simulated date). The view routes to
`record_backtest_trade()` instead of `AgentDecision` creation + Celery trade task.
Circuit breaker checks are skipped.

### `POST /api/agent/backtest-cycle-complete/`

Bot-token authenticated (same as other agent endpoints). Called by OpenClaw after
processing all tickers for one simulated day. Advances `simulated_date` via the
Alpaca calendar and returns:

```json
{"simulated_date": "2024-03-18", "status": "running"}
```

`status=completed` signals OpenClaw to stop cycling.

---

## OpenClaw Changes

### `market_data.fetch_historical(ticker, api_key, secret_key, as_of_date)`

Added to `skills/market_data.py`. Identical computation to `fetch()` but uses
`end = as_of_date` instead of `end = yesterday`. No yfinance fallback.

### `trade_orchestrator.run()`

- Reads `is_backtest`, `backtest_status`, `simulated_date` from `bot_config`
- If paused → returns early with `backtest_running=False`
- Skips market-open check when `is_backtest=True`
- Calls `fetch_historical()` per ticker instead of `fetch()`
- Passes `execution_price=mdata.current_price` in `submit_decision()` payload
- At end: calls `_complete_backtest_cycle()` → `django_client.backtest_cycle_complete()`
- Sets `OrchestratorResult.backtest_running` based on response status

### `main.py` — Turbo Mode

```python
backtest_turbo = run_cycle(django_client, config)

while True:
    if backtest_turbo:
        time.sleep(1)  # prevents tight error loop
        backtest_turbo = run_cycle(django_client, config)
    else:
        schedule.run_pending()
        time.sleep(30)
```

When `backtest_turbo=True`, cycles fire immediately with no 15-min wait.
Falls back to normal scheduler when backtest completes, is stopped, or is paused.

---

## User-Facing REST Endpoints

All under `/api/` prefix, JWT auth:

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/backtest/` | List all backtests for this portfolio |
| `POST` | `/api/backtest/start/` | Start new: `{start_date, end_date}` |
| `GET` | `/api/backtest/active/` | Current active backtest or null |
| `POST` | `/api/backtest/pause/` | Pause active backtest |
| `POST` | `/api/backtest/resume/` | Resume paused backtest |
| `POST` | `/api/backtest/stop/` | Stop (partial results saved) |
| `GET` | `/api/backtest/<id>/results/` | Full results: trades, chart, summary |

---

## Common Failure Modes

| Mistake | Correct approach |
|---|---|
| Using `fetch()` during backtest | Use `fetch_historical(ticker, ..., as_of_date=sim_date)` |
| Submitting backtest decisions to real Alpaca | Check `is_backtest` in `SubmitDecisionView` BEFORE circuit breaker |
| Starting a sim without Alpaca keys | `start_backtest()` validates `alpaca_key_is_set` upfront |
| Advancing date with local weekday math | Use `alpaca_service.get_trading_calendar()` — authoritative for holidays |
| Allowing multiple active backtests | `start_backtest()` checks `get_active_backtest()` and raises if one exists |
| Modifying live `Trade`/`AgentDecision` during backtest | Backtest path creates `BacktestTrade` only — never touches live models |

---

## Date Advancement Flow

1. OpenClaw calls `POST /api/agent/backtest-cycle-complete/`
2. `BacktestCycleCompleteView` calls `advance_backtest(backtest)`
3. `advance_backtest` calls `take_portfolio_snapshot(backtest)` for current day
4. Calls `get_trading_calendar(portfolio, current+1, current+30)` via Alpaca API
5. Uses `trading_days[0]` as `next_day`
6. If `next_day > end_date` → mark `completed`; else → `simulated_date = next_day`
7. Returns `{simulated_date, status}` to OpenClaw

If the calendar call fails (e.g. keys expire mid-backtest), falls back to
`current_date + timedelta(days=1)` — safe degradation, may include weekends.
