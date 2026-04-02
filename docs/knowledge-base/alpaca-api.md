# Alpaca API — Knowledge Base

> Read this before adding any Alpaca API call. All calls must go through
> `backend/portfolios/services/alpaca_service.py` — never call the SDK anywhere else.

---

## SDK Version

`alpaca-py 0.29.x` — installed via `requirements.txt`.

---

## Authentication

Alpaca uses two header credentials, handled automatically by the SDK client:

| Header | Value |
|---|---|
| `APCA-API-KEY-ID` | Alpaca API key |
| `APCA-API-SECRET-KEY` | Alpaca secret key |

Keys are **never stored decrypted**. They are decrypted from the database via
`key_service.decrypt_api_key()` immediately before constructing a client, then
discarded when the function returns.

---

## Base URLs

| Environment | URL |
|---|---|
| **Paper trading (required)** | `https://paper-api.alpaca.markets` |
| Live trading (forbidden) | `https://api.alpaca.markets` |
| Market data | `https://data.alpaca.markets` |

`ALPACA_BASE_URL` in `.env` must always be `https://paper-api.alpaca.markets`.
The service validates this at client construction time and raises `ImproperlyConfigured`
if the live URL is detected. This is a hard guard — do not remove it.

---

## Client Construction Pattern

Always construct clients **inside** the service function, never at module level.
This ensures decrypted keys don't linger in memory beyond the function call.

```python
from alpaca.trading.client import TradingClient
from alpaca.data.historical import StockHistoricalDataClient
from users.services.key_service import decrypt_api_key

def _get_trading_client(user):
    api_key = decrypt_api_key(user.alpaca_api_key_encrypted)
    secret_key = decrypt_api_key(user.alpaca_secret_key_encrypted)
    _validate_base_url()                        # guards against live URL
    return TradingClient(api_key, secret_key, paper=True)

def _get_data_client(user):
    api_key = decrypt_api_key(user.alpaca_api_key_encrypted)
    secret_key = decrypt_api_key(user.alpaca_secret_key_encrypted)
    return StockHistoricalDataClient(api_key, secret_key)
```

---

## Key SDK Classes and Methods

### Trading Client — `alpaca.trading.client.TradingClient`

| Method | Returns | Notes |
|---|---|---|
| `get_account()` | `TradeAccount` | Cash, portfolio value, buying power |
| `get_all_positions()` | `list[Position]` | All open positions |
| `get_clock()` | `Clock` | Market open/close status |
| `submit_order(OrderRequest)` | `Order` | Place market or limit order |

### TradeAccount Fields (relevant subset)

| Field | Type | Notes |
|---|---|---|
| `cash` | str (Decimal) | Available cash |
| `portfolio_value` | str (Decimal) | Total account value |
| `buying_power` | str (Decimal) | Buying power available |
| `trading_blocked` | bool | True if account is blocked |
| `account_blocked` | bool | True if account is suspended |

### Position Fields (relevant subset)

| Field | Type | Notes |
|---|---|---|
| `symbol` | str | Ticker e.g. "AAPL" |
| `qty` | str (Decimal) | Quantity held |
| `avg_entry_price` | str (Decimal) | Average cost basis |
| `current_price` | str (Decimal) | Last known price |
| `market_value` | str (Decimal) | qty × current_price |
| `unrealized_pl` | str (Decimal) | Unrealized P&L |
| `side` | PositionSide | `long` or `short` |

### Clock Fields

| Field | Type | Notes |
|---|---|---|
| `is_open` | bool | True if market is currently open |
| `next_open` | datetime | Next market open time (UTC) |
| `next_close` | datetime | Next market close time (UTC) |
| `timestamp` | datetime | Time of this clock reading |

### Order Fields (relevant subset)

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | Alpaca's order ID |
| `status` | OrderStatus | `accepted`, `filled`, `rejected`, etc. |
| `filled_avg_price` | str (Decimal) or None | None until filled |
| `filled_qty` | str (Decimal) or None | None until filled |
| `symbol` | str | Ticker |

### Market Order Request

```python
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

order = MarketOrderRequest(
    symbol="AAPL",
    qty=10,
    side=OrderSide.BUY,       # or OrderSide.SELL
    time_in_force=TimeInForce.DAY,
)
```

### Data Client — `alpaca.data.historical.StockHistoricalDataClient`

| Method | Request class | Returns |
|---|---|---|
| `get_stock_latest_quote(req)` | `StockLatestQuoteRequest` | `dict[str, Quote]` |

### Quote Fields (relevant subset)

| Field | Type | Notes |
|---|---|---|
| `ask_price` | float | Best ask |
| `bid_price` | float | Best bid |
| `timestamp` | datetime | Quote time |

Midpoint price = `(ask_price + bid_price) / 2` — used for position size validation.

---

## Error Handling

All Alpaca errors raise `alpaca.common.exceptions.APIError`.

| `status_code` | Meaning | BotFolio action |
|---|---|---|
| 403 | Invalid credentials / unauthorized | Write `BotPauseLog`, set `is_running=False`, surface error |
| 422 | Validation error (bad order params) | Log error, do not pause bot |
| 429 | Rate limited | Log error, do not retry — let Celery reschedule |
| 5xx | Alpaca server error | Log error, do not retry |

**Never log the API key or secret in error messages.** Log only the status code
and Alpaca's error message string.

```python
from alpaca.common.exceptions import APIError

try:
    result = client.get_account()
except APIError as exc:
    logger.error("Alpaca API error", status_code=exc.status_code, error=str(exc))
    # Do NOT include api_key or secret_key in log context
```

---

## Paper Trading Validation

When a user saves Alpaca keys, `validate_paper_keys()` must:
1. Attempt `TradingClient(key, secret, paper=True).get_account()`
2. If `APIError` with `status_code=403` → invalid keys, reject with a user-facing error
3. If success → keys are valid paper trading credentials

We do **not** attempt to call the live trading URL to check. The SDK's `paper=True`
flag directs all calls to the paper endpoint, so a successful auth confirms paper access.

---

## Market Hours

`is_market_open()` calls `TradingClient.get_clock()`. The US stock market is
open Monday–Friday 09:30–16:00 ET, excluding federal holidays.

Always use `is_market_open()` as the authoritative source. **Never** compute
market hours locally from UTC weekday/time — this breaks on holidays, early
closes, and DST transitions.

### Market Status Endpoint

`GET /api/portfolio/market-status/` — returns `{ "market_open": bool }`.
Polled by the React frontend every 60 s and passed to components that need it.

### How market_open flows through the stack

1. **Backend** — `is_market_open(portfolio)` → Alpaca `get_clock()` → `clock.is_open`
2. **Agent API** — `BotConfigView` includes `market_open` in the bot-config payload
3. **OpenClaw** — `trade_orchestrator.run()` reads `bot_config["market_open"]` and
   returns early if False. No local UTC day-of-week calculation anywhere.
4. **Frontend** — `Dashboard` polls `GET /api/portfolio/market-status/` and passes
   `marketOpen` prop to `<Mascot>`. `WatchlistCharts` uses `result.market_open`
   from the watchlist-prices response to gate its auto-refresh interval.

**Removed:** `isMarketHours()` (Mascot.jsx, WatchlistCharts.jsx) and
`_is_market_hours()` (openclaw_agent/main.py) — these were local UTC calculations
that incorrectly treated the local container day as the market day.

---

## Watchlist Prices Endpoint

`GET /api/portfolio/watchlist-prices/?period=<1D|1W|1M|3M>`

Returns historical price bars for every ticker in the user's `BotConfig.watchlist`.
Tickers are read server-side — **no ticker input is accepted from the caller**.

### Query Parameters

| Parameter | Values | Default | Description |
|---|---|---|---|
| `period` | `1D`, `1W`, `1M`, `3M` | `1D` | Time window and bar resolution |

### Period → Alpaca Request Mapping

| Period | Bar resolution | Look-back window |
|---|---|---|
| `1D` | 5-minute bars | 2 days (ensures last trading day is always present) |
| `1W` | Daily bars | 7 days |
| `1M` | Daily bars | 30 days |
| `3M` | Daily bars | 90 days |

### Response Schema

```json
{
  "market_open": true,
  "period": "1D",
  "charts": [
    {
      "ticker": "AAPL",
      "current_price": 189.45,
      "change_pct": 1.23,
      "bars": [
        { "t": "2024-01-15T14:30:00+00:00", "c": 187.10 },
        { "t": "2024-01-15T14:35:00+00:00", "c": 187.85 }
      ]
    },
    {
      "ticker": "TSLA",
      "current_price": null,
      "change_pct": null,
      "bars": []
    }
  ]
}
```

`current_price` and `change_pct` are `null` when Alpaca returns no bars for a ticker
(e.g. outside market hours for a brand-new account). The frontend shows a clean empty
state in that case.

### Service Function

`alpaca_service.get_watchlist_prices(portfolio, period)` — uses `StockBarsRequest`
via `_get_data_client(user)`. Also calls `is_market_open(portfolio)` to populate
`market_open` in the response. Both calls happen per HTTP request; no caching.

### SDK Imports Added

```python
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

TimeFrame(5, TimeFrameUnit.Minute)  # 5-minute bars
TimeFrame.Day                        # daily bars
```

---

## Trading Calendar

The Alpaca trading calendar endpoint returns valid US trading days — authoritative
for weekends, federal holidays, and early closes.

**Never compute the next trading day via local weekday arithmetic.** Use the
calendar API instead.

### Service Function

`alpaca_service.get_trading_calendar(portfolio, start, end) → list[datetime.date]`

Returns a list of `datetime.date` objects for every trading day in `[start, end]`.
Used by `backtest_service.advance_backtest()` to find the next simulated trading day.

### SDK Usage

```python
from alpaca.trading.requests import GetCalendarRequest

client = _get_trading_client(portfolio.user)
request = GetCalendarRequest(
    start="2024-01-01",  # ISO date string
    end="2024-01-31",
)
calendar = client.get_calendar(request)  # list[Calendar]
trading_days = [c.date for c in calendar]  # list[datetime.date]
```

### Calendar Object Fields

| Field | Type | Notes |
|---|---|---|
| `date` | `datetime.date` | The trading day |
| `open` | `datetime.time` | Market open time (ET) |
| `close` | `datetime.time` | Market close time (ET) |

---

## Position Size Validation Formula

Before placing any order:

```
proposed_value = quantity × current_price
pct_of_portfolio = (proposed_value / portfolio.total_value) × 100
assert pct_of_portfolio <= botconfig.max_position_size_pct
```

`current_price` is fetched via `StockLatestQuoteRequest` midpoint immediately
before order submission. This is defence-in-depth — OpenClaw also checks this,
but Django re-validates server-side.
