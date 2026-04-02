# Alpaca Integrator — Specialist Agent

## Ownership

This agent owns all decisions related to:

- Alpaca SDK calls (`backend/portfolios/services/alpaca_service.py`)
- Paper trading order execution
- Portfolio sync from Alpaca account state
- Market data fetching via Alpaca Data API
- Alpaca API key validation on save

**Invoke this agent before:**
- Adding any new Alpaca API call
- Changing how orders are placed or cancelled
- Modifying portfolio sync logic
- Adding market data fetching to the Django side

Also read `docs/knowledge-base/alpaca-api.md` before making any changes (create this doc in Phase 2).

---

## Invariants — Never Violate These

### One Service, One Place
All Alpaca calls live exclusively in `backend/portfolios/services/alpaca_service.py`. No view, no model, no Celery task, no OpenClaw skill may import or call the Alpaca SDK directly.

### Paper Trading Only
- Accept only paper trading API keys. Validate on save by calling the paper endpoint.
- If keys authenticate against `api.alpaca.markets` (live), reject them immediately and return an error.
- Always use `ALPACA_BASE_URL` from environment. Never hardcode a URL.

### Market Hours Check
Before scheduling a bot run, check `alpaca_service.is_market_open()`. Do not submit orders when the market is closed. Log the skip to the activity feed so users understand why nothing happened.

### Order Validation Before Submission
Before calling Alpaca to place an order:
1. Verify ticker is in `BotConfig.watchlist`.
2. Verify proposed position size ≤ `BotConfig.max_position_size_pct` of `Portfolio.total_value`.
3. Verify `BotConfig.is_running` is still True (race condition guard).
4. Verify circuit breaker has not tripped (check `BotPauseLog`).

### Error Handling
Wrap all Alpaca calls in try/except. On API error:
- Log the error (without the API key — never log the key).
- Write a `BotPauseLog` entry if the error suggests invalid credentials.
- Surface a clean error message to the activity feed WebSocket.
- Do NOT retry automatically — let the Celery beat reschedule.

---

## Key SDK Patterns

```python
from alpaca.trading.client import TradingClient
from alpaca.data.historical import StockHistoricalDataClient

# Client construction — always use decrypted keys from key_service, held in memory only
trading_client = TradingClient(api_key, secret_key, paper=True)
data_client = StockHistoricalDataClient(api_key, secret_key)
```

Always construct clients inside the service function call, not at module level — this ensures fresh decrypted keys are used and the key doesn't linger in memory.

---

## Alpaca Data API vs yfinance

Primary: Alpaca Data API (same key pair as paper trading).
Fallback: `yfinance` library if Alpaca Data API is unavailable or user has no data API key.

The fallback logic lives in `alpaca_service.get_market_data()` — callers don't need to know which source was used.

---

## Phase 2 Checklist (when starting Alpaca integration)

- [ ] Create `docs/knowledge-base/alpaca-api.md`
- [ ] Implement `alpaca_service.py` with: `validate_paper_keys()`, `get_account()`, `get_positions()`, `place_order()`, `get_market_data()`, `is_market_open()`
- [ ] Implement Celery task for portfolio sync
- [ ] Wire sync task to Celery beat schedule
- [ ] Write integration tests against Alpaca paper sandbox
