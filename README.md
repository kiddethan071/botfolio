# BotFolio

> **Work in Progress** — This project is actively under development and is not yet complete. Features may be incomplete, unstable, or subject to change.

An AI-powered paper trading platform where users configure autonomous trading bots that operate on simulated portfolios using real US stock market data. No real money is ever involved.

---

## What It Does

BotFolio lets you spin up a personal trading bot, configure its strategy and risk tolerance, and watch it make real-time decisions against live market data — all without risking actual capital. You can review every trade the bot makes, approve or reject its decisions before they execute (depending on your risk mode), and replay historical market periods to evaluate how your strategy would have performed.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django + Django REST Framework |
| Database | PostgreSQL |
| Task Queue | Celery + Redis |
| Real-time | Django Channels (WebSockets) |
| AI Agent | OpenClaw (custom Python agent) |
| Bot Brain | Claude Haiku (Anthropic) |
| Market Data | Alpaca Paper Trading API |
| Frontend | React + Tailwind CSS + Recharts |
| Containerization | Docker Compose |

---

## Market Coverage

BotFolio connects exclusively to **US equity markets** via the [Alpaca Paper Trading API](https://alpaca.markets/). It trades stocks — no crypto, no options, no prediction markets. The UI includes quick-add buttons for common tickers (AAPL, TSLA, NVDA, MSFT, AMZN, GOOGL, META, AMD, SPY, QQQ), and users can add any US-listed ticker to their watchlist manually.

Market open/closed status is always fetched authoritatively from Alpaca's clock API — the bot correctly handles US market holidays, early closes, and DST without any hardcoded schedule logic.

---

## The OpenClaw AI Agent

OpenClaw is a standalone Python process that runs independently of Django and communicates with it exclusively over HTTP. It is **not** a library embedded in the Django app — it is a separate service that Django acts as the authority for.

### How it works

Every 15 minutes (configurable), OpenClaw runs a full trading cycle:

1. **Fetches its config** from Django's internal agent API (`GET /api/agent/bot-config/`). This response includes the user's watchlist, strategy, risk level, allocated capital, market open/closed status, and decrypted API credentials — all in one call.
2. **Checks market status.** If the market is closed, the cycle exits immediately.
3. **For each ticker in the watchlist**, it chains four skills in sequence:
   - `market_data` — fetches live OHLCV bars from Alpaca
   - `strategy_analysis` — applies the configured strategy (Momentum, Moving Average Crossover, or RSI) to generate a signal
   - `decision_maker` — passes the signal to Claude Haiku, which decides whether to buy, sell, or hold, assigns a confidence level (low/medium/high), and writes a plain-English reasoning explanation
   - `trade_executor` — submits the decision to Django via `POST /api/agent/submit-decision/`
4. **Django takes it from there** — applying the circuit breaker, routing to the approval queue or executing immediately based on risk level, placing the order via Alpaca, and broadcasting the event over WebSockets.

### User configuration

Users configure OpenClaw entirely through the BotFolio UI — there is no separate config file or CLI to touch. The **Bot Config** page (`/bot`) exposes:

- **Strategy** — Momentum, Moving Average Crossover, or RSI (with live explainer panels describing how each works)
- **Risk Level** — Conservative, Moderate, or Aggressive (controls both position sizing and the approval workflow)
- **Watchlist** — tickers the bot should analyze each cycle
- **Allocated Capital** — a capital ceiling that caps total position sizes regardless of portfolio size
- **Stop-Loss %** and **Max Position Size %** — set automatically by risk level but visible to the user

API credentials (Alpaca keys and Anthropic API key) are entered once on the **Settings** page, stored encrypted per-user in the database, and delivered to OpenClaw per-cycle by Django. They are never stored in environment variables or on disk in plaintext.

---

## Approval Modes

The risk level setting controls not just position sizing but the entire trade approval workflow. There are three modes:

### Conservative
The bot analyzes the market and generates trade signals, but **executes nothing automatically**. Every decision — regardless of confidence — is queued for your review. You see the ticker, action (buy/sell), quantity, confidence level, and Claude's plain-English reasoning before deciding to approve or reject. Best for users who want to stay in control of every trade.

### Moderate
The bot **auto-executes medium and high confidence signals** without asking. Only low-confidence signals are held for your approval. This balances automation with oversight — the bot handles the clear-cut calls while flagging the uncertain ones for human review.

### Aggressive
**Fully autonomous.** The bot executes all signals automatically without any approval step. Larger position sizes (up to 20% of allocated capital per position) and a wider stop-loss (8%) reflect the higher risk tolerance.

The approval queue is surfaced on the **My Bot** home page as a side panel, and as a dedicated tab on the **Portfolio** page.

---

## Frontend

The UI is a full React single-page application with a global dark theme. The primary navigation has five sections:

### My Bot (`/`)
The main dashboard. Shows a personality mascot (three emotional states based on P&L), bot name, running status, current strategy and risk tags, a portfolio performance chart (updated every 60 seconds), a live WebSocket activity feed showing real-time trade events and decisions, and the pending approvals panel.

### Portfolio (`/portfolio`)
Three tabs:
- **Overview** — portfolio value, cash balance, P&L, and current positions
- **Trade History** — paginated log of all executed trades with price, quantity, and bot reasoning
- **Approvals** — the pending approval queue

### Markets (`/markets`)
A responsive grid of mini price charts for every ticker in the watchlist. Supports 1D, 1W, 1M, and 3M period toggles and auto-refreshes during market hours.

### Bot Replay (`/replay`)
A backtesting engine. Users select a historical date range, and OpenClaw re-runs its full trading cycle against historical OHLCV data for each simulated trading day. The replay advances one day per cycle and can be run at 1x, 5x, 10x, or Max speed. Results show a portfolio value chart over the backtest period and a full trade log with simulated prices and Claude's reasoning for each decision.

### Settings (`/settings`)
API key management (Alpaca and Anthropic keys, stored encrypted), trading mode toggle (Live Paper Trading vs. Bot Replay), and account details.

---

## Security Model

- API keys are encrypted with Fernet before being written to the database. The encryption key lives in environment variables only.
- Keys are never returned in API responses to the browser, never logged, and never written to disk.
- OpenClaw receives decrypted credentials from Django per-cycle over the internal Docker network — they exist in memory only during that cycle.
- The Alpaca SDK's silent env-var fallback is explicitly blocked: Django raises a `ValueError` before calling the SDK if either key is blank.

---

## Running Locally

All services run inside Docker. This is the only supported way to run the project.

```bash
# Start all services
docker compose up -d

# Run Django migrations
docker compose exec django python manage.py migrate

# Create a superuser
docker compose exec django python manage.py createsuperuser

# Stop OpenClaw during development to avoid burning API credits
docker compose stop openclaw
```

| Service | URL |
|---|---|
| Frontend (React) | http://localhost:5173 |
| Django / API | http://localhost:8000 |
| Django Admin | http://localhost:8000/admin/ |

After starting the app, register an account, then go to **Settings** to enter your Alpaca paper trading keys and Anthropic API key before starting the bot.

**Do not run `npm` or `python` directly on the host.** `node_modules` is managed inside the container.

---

## Environment Variables

Create a `.env` file in the project root. **Never commit it.**

```env
SECRET_KEY=<long random string>
DATABASE_URL=postgres://...
REDIS_URL=redis://...
FIELD_ENCRYPTION_KEY=<generated Fernet key>
ALPACA_BASE_URL=https://paper-api.alpaca.markets
OPENCLAW_BOT_TOKEN=<generated token>
```

Alpaca API keys and the Anthropic API key are **not** set in `.env` — they are entered per-user through the Settings UI and stored encrypted in the database.

---

## Project Status

| Phase | Status |
|---|---|
| 1A — Backend Foundation | Complete |
| 1B — Alpaca Integration | Complete |
| 1C — OpenClaw Agent | Complete |
| 1D — React Frontend | Complete |
| 1E — End-to-End Integration | Complete |
| 2 — UI Polish | Complete |
| 3 — Navigation + Dark Theme | Complete |
| **4 — Testing + Live Session** | **In Progress** |

Remaining work includes integration tests for the agent API endpoints, a live paper trading session with real Alpaca and Anthropic credentials, and adding Celery Flower for task queue monitoring.
