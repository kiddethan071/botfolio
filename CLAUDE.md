# BotFolio — Project Constitution
> Tier 1 Hot Memory | Load this file at the start of every Claude Code session

---

## What This Project Is

BotFolio is an AI-powered paper trading web platform. Users configure AI bots that trade simulated portfolios using real market data. No real money is ever involved.

**Stack:** Django + PostgreSQL (backend) | React (frontend) | OpenClaw (AI agent) | Alpaca Paper Trading API | Claude Haiku (bot brain) | Celery + Redis (task queue) | Django Channels (WebSockets)

**Repo structure:**
```
botfolio/
├── CLAUDE.md                  ← you are here
├── agents/                    ← Tier 2 specialist agent specs
├── docs/knowledge-base/       ← Tier 3 subsystem documentation
├── backend/                   ← Django project
├── frontend/                  ← React app
└── openclaw_agent/            ← OpenClaw workspace and skills
```

---

## Non-Negotiable Rules

### Security — API Keys
- NEVER store API keys in plaintext. Always encrypt with Fernet before writing to DB.
- NEVER log API keys. NEVER return them in API responses.
- NEVER write decrypted keys to disk anywhere.
- The encryption key lives in environment variables only.
- If you touch anything in `users/`, `portfolios/`, or `agent_api/` that involves API keys, consult `docs/knowledge-base/api-key-security.md` first.

### Django Conventions
- All models go in their app's `models.py`. No cross-app model imports except through services.
- Business logic goes in `services.py` files, not in views or models.
- Views are thin — they validate input, call a service, return a response.
- All API endpoints use DRF serializers. No raw JSON construction in views.
- Use `select_related` and `prefetch_related` — never trigger N+1 queries.
- Every model needs `created_at` and `updated_at` timestamps.

### React Conventions
- All API calls go through a centralized `api/` module, never fetch() directly in components.
- WebSocket connection managed in a single custom hook `useActivityFeed`.
- No inline styles — use CSS modules or Tailwind utility classes.
- Loading and error states required for every async operation.

### OpenClaw Skills
- Skills are read-only toward user data. They receive what Django sends them, nothing more.
- Skills NEVER read from the Django database directly.
- All trade decisions POST to Django's `/api/agent/submit-decision/` endpoint.
- Skills must include plain English reasoning with every decision.
- Consult `docs/knowledge-base/openclaw-integration.md` before modifying any skill.

### Testing
- Every Django service function needs a unit test.
- Every API endpoint needs an integration test.
- OpenClaw skills are tested by running them against Alpaca paper trading, never real markets.

---

## Agent Trigger Table

Before making changes, check which specialist agent to invoke:

| Working in... | Invoke agent |
|---|---|
| `backend/portfolios/` or `backend/users/` | `agents/django-architect.md` |
| `backend/agent_api/` | `agents/django-architect.md` + `agents/openclaw-specialist.md` |
| `openclaw_agent/skills/` | `agents/openclaw-specialist.md` |
| `frontend/src/` | `agents/frontend-builder.md` |
| Trading strategy logic | `agents/trading-logic-designer.md` |
| Alpaca API calls | `agents/alpaca-integrator.md` |
| API key handling anywhere | `agents/security-reviewer.md` + read `docs/knowledge-base/api-key-security.md` |
| Auth views, permission classes, encrypted fields | `agents/security-reviewer.md` (mandatory) |

---

## Current Build Phase

> **Update this section at the start of each session.**

Phase: [x] 1A Backend Foundation [x] 1B Alpaca [x] 1C OpenClaw [x] 1D Frontend [x] 1E Integration [x] 2 Polish

Last completed task: Phase 3 — Navigation restructure + global dark theme (2026-03-24).
1. alpaca_key_last4 bug fixed — `plaintext_last4()` added to key_service.py; serializer now decrypts and shows last 4 chars of plaintext key.
2. allocated_capital added to BotConfig model (migration 0003); exposed in BotConfigSerializer and BotConfigReadSerializer (sent to OpenClaw); set to starting_capital on portfolio creation; backfilled on existing records. trade_orchestrator uses it to cap position size at allocated_capital × max_position_size_pct / 100. BotConfig page has new Allocated Capital input. Dashboard shows Bot Capital stat card.
3. P&L chart on Dashboard — GET /api/portfolio/chart/ returns running cash balance time-series from trade history. recharts LineChart with green/red colouring based on direction. Polls every 60s.
4. Bot mascot SVG — three states: happy (P&L > +1%), neutral, nervous (P&L < -1%). Inline SVG in Mascot.jsx, displayed on Dashboard beside stat cards.
5. TradeHistory pagination — 20 trades per page via DRF PageNumberPagination. Frontend shows page N of M, Previous/Next buttons.
6. UI fixes batch (2026-03-24):
   - Chart tooltip: removed Recharts slide animation; replaced with 100ms CSS fade-in via wrapperStyle + @keyframes in index.css.
   - Allocated capital validation: `step="100"` → `step="1"` on number input; was causing HTML step-mismatch rejection of round numbers like $5000.
   - Popular stocks quick-add: grid of badge buttons (AAPL, TSLA, NVDA, MSFT, AMZN, GOOGL, META, AMD, SPY, QQQ) on BotConfig page; badges turn indigo + checkmark when ticker already in watchlist.
   - P&L bug: P&L stat card now shows $0.00 / +0.00% until trade history exists (chartData.length > 1), preventing misleading percentages before first sync.
   - Mascot status: message now reflects actual bot state — "Bot is stopped" / "Market is closed" / "Watching the market…" / "All systems go!" based on is_running, market hours check, and trade history.
   - Settings email: email row hidden if user has no email set.
   - BotConfig save toast: green success toast for 3s after save; red error on failure.
   - Activity Feed idle: when WebSocket connected but no events, shows "Connected — waiting for bot activity" instead of generic placeholder.
7. Credential flow redesign (2026-03-24) — Alpaca and Claude API keys no longer read from .env by OpenClaw. Keys are stored encrypted per-user in Django DB (Settings page UI), decrypted by `BotConfigReadSerializer`, and delivered to OpenClaw per-cycle via `GET /api/agent/bot-config/`. `_decrypt_user_keys()` helper added to `alpaca_service.py` to guard against empty keys and prevent the Alpaca SDK from silently falling back to env vars. `ALPACA_BASE_URL` added to Django settings (was missing from `base.py`).
8. BotConfig live explainer panels (2026-03-24) — `RiskExplainer` and `StrategyExplainer` components render to the right of the config form on desktop, below on mobile. Driven by `RISK_INFO` and `STRATEGY_INFO` data objects in `BotConfig.jsx`. Update instantly on dropdown change — pure derived renders from form state, no save required.
9. Watchlist Charts (2026-03-24) — `GET /api/portfolio/watchlist-prices/?period=<1D|1W|1M|3M>` returns historical bars for all watchlist tickers. Dashboard renders a responsive 2-column chart grid via `WatchlistCharts.jsx`. Period toggle, empty states, market-closed label, auto-refresh during market hours.
10. Timezone/market status fix (2026-03-24) — All local UTC day-of-week calculations removed. `isMarketHours()` deleted from Mascot.jsx and WatchlistCharts.jsx; `_is_market_hours()` and all `_MARKET_*` constants deleted from openclaw_agent/main.py. Authoritative market status now flows from Alpaca `get_clock()` through the stack:
    - `GET /api/portfolio/market-status/` → `{ market_open: bool }` — polled by Dashboard every 60s, passed as prop to `<Mascot>`.
    - `market_open` included in `GET /api/agent/bot-config/` response — OpenClaw's `trade_orchestrator.run()` returns early if False.
    - `WatchlistCharts` uses `result.market_open` from watchlist-prices response to gate its auto-refresh interval.
    - `is_market_open()` now catches `ValueError` (unconfigured keys) as well as `APIError`, both fail safe (returns False).

10. Timezone/market status fix (2026-03-24) — All local UTC day-of-week calculations removed. `isMarketHours()` deleted from Mascot.jsx and WatchlistCharts.jsx; `_is_market_hours()` and all `_MARKET_*` constants deleted from openclaw_agent/main.py. Authoritative market status now flows from Alpaca `get_clock()` through the stack:
    - `GET /api/portfolio/market-status/` → `{ market_open: bool }` — polled by Dashboard every 60s, passed as prop to `<Mascot>`.
    - `market_open` included in `GET /api/agent/bot-config/` response — OpenClaw's `trade_orchestrator.run()` returns early if False.
    - `WatchlistCharts` uses `result.market_open` from watchlist-prices response to gate its auto-refresh interval.
    - `is_market_open()` now catches `ValueError` (unconfigured keys) as well as `APIError`, both fail safe (returns False).
11. Navigation restructure + global dark theme (2026-03-24):
    - **New nav**: My Bot (`/`), Portfolio (`/portfolio`), Markets (`/markets`), Bot Replay (`/replay`), Settings (`/settings`). Bot Config remains at `/bot` (linked from My Bot via Configure button, not in primary nav). (Order updated in item 14.)
    - **My Bot** — new primary home page: prominent mascot (w-28), bot name from `portfolio.name`, Real Time · Paper Trading label, status dot + Start/Stop, strategy/risk tags, portfolio performance chart, live activity feed. Replaces Dashboard as default landing page.
    - **Portfolio** — tabbed page: Overview (stats + positions), Trade History, Approvals. Consolidates the old Dashboard, TradeHistory, and PendingApprovals pages.
    - **Markets** — dedicated page wrapping `<WatchlistCharts>`.
    - **Bot Replay** — placeholder "Coming Soon" page.
    - **Dark theme** — `#0D1117` background, `#161B22` card surfaces, `#E6EDF3` primary text, `#8B949E` muted, `#4F8EF7` accent. Green `#00C853` / red `#FF1744` for gains/losses. JetBrains Mono for numbers and prices (loaded via Google Fonts in `index.html`). Custom Tailwind colors: `dk-bg`, `dk-surface`, `dk-surface2`, `dk-border`, `dk-text`, `dk-muted`, `dk-dim`, `dk-accent`, `dk-gain`, `dk-loss`.
    - Legacy routes `/dashboard`, `/activity`, `/trades`, `/approvals` redirect to their new locations.
12. Bot Replay — full implementation (2026-03-24):
    - **3 new models**: `Backtest`, `BacktestTrade`, `BacktestPortfolioSnapshot` in `portfolios/models.py`. Migration `0004_backtest_models.py`.
    - **Service**: `portfolios/services/backtest_service.py` — start/pause/resume/stop/advance/record trade/snapshot/results.
    - **Alpaca calendar**: `alpaca_service.get_trading_calendar(portfolio, start, end)` → list of trading days. Used by `advance_backtest` to skip weekends/holidays.
    - **Agent API**: `BotConfigView` injects `is_backtest`, `backtest_status`, `simulated_date`, frozen config fields when backtest active. `SubmitDecisionView` routes to `record_backtest_trade` before circuit breaker. New `BacktestCycleCompleteView` at `POST /api/agent/backtest-cycle-complete/`.
    - **User REST API**: 7 endpoints under `/api/backtest/` (list, start, active, pause, resume, stop, results).
    - **OpenClaw**: `market_data.fetch_historical()` added. `trade_orchestrator` checks `is_backtest`, calls `fetch_historical` per ticker, passes `execution_price` in submit payload, calls `backtest_cycle_complete` at end. `OrchestratorResult.backtest_running` flag. `main.py` turbo loop: cycles immediately when `backtest_running=True`.
    - **Frontend**: `BotReplay.jsx` fully implemented (setup form, active progress view with progress bar, results view with chart + trades table). `Layout.jsx` amber banner when backtest is running. `api/backtest.js` API module.
    - **Docs**: `docs/knowledge-base/backtest-engine.md` created. Alpaca calendar section added to `alpaca-api.md`.
13. Bug fix — `BacktestActiveView` 204 (2026-03-24): `Response(None)` returned empty body; DRF JSONRenderer serialises `None` as `b''` not `b'null'`. Changed to `Response(status=HTTP_204_NO_CONTENT)`. `client.js` already handles 204 → returns `null`.
14. UI/UX polish batch (2026-03-24):
    - **Nav reorder**: My Bot → Portfolio → Markets → Bot Replay → Settings.
    - **Trading Mode toggle in Settings**: New "TRADING MODE" card above API Keys. Two pill buttons — Live Paper Trading / Bot Replay. State persists via `PUT /api/bot-config/` (`replay_mode_enabled` field). Helper text shown when Bot Replay selected. `BotConfig.replay_mode_enabled` BooleanField added (default False). Migration `0005_replay_mode_and_backtest_speed.py`.
    - **Speed control on Bot Replay**: `Backtest.speed` field (choices: `1x/5x/10x/max`, default `max`). `SpeedControl` component in setup form (pre-run) and active view (mid-run). `POST /api/backtest/set-speed/` updates active backtest speed live. Agent API injects `backtest_speed` into bot-config response. OpenClaw reads speed per-cycle; `OrchestratorResult.backtest_cycle_delay_s` maps speed to inter-cycle sleep (`max=0s, 10x=0.5s, 5x=1.5s, 1x=5.0s`). `run_cycle()` returns `tuple[bool, float]`; turbo loop in `main.py` applies the delay.

17. Bug fix — portfolio chart stuck / sync not updating chart (2026-03-25): Two bugs. (1) `_build_chart_data` in `portfolios/views.py` built data points only from `Trade` records — with zero trades it returned one point (portfolio creation date) and never advanced. `sync_account` updates `portfolio.total_value` and `updated_at` but `_build_chart_data` never read those fields. Fix: always append a final data point using `portfolio.updated_at.date()` and `portfolio.total_value`, skipping only if date and value already match the last point. (2) `handleSync` in `Portfolio.jsx` and `Dashboard.jsx` refreshed `portfolio` and `positions` after sync but never called `chartRefresh()`. Fix: added `chartRefresh()` call in both sync handlers.

16. Bug fix — Bot Replay turbo loop never engaging (2026-03-25): `schedule.every(...).do(run_cycle)` in `main.py` discards `run_cycle`'s return value. When a scheduler-triggered cycle runs during an active backtest and returns `(True, 0.0)`, `backtest_turbo` is never updated — turbo mode never engages. Root cause: the `schedule` library treats `run_cycle` as a fire-and-forget callback. Fix: removed `schedule` entirely; replaced with a manual `time.monotonic()` timer in the `else` branch. Every call to `run_cycle` is now a direct call whose return value is captured. The "market is closed" log appearing during backtest was a symptom — it fired on the initial startup cycle (before the backtest was started), not a separate code bug; the orchestrator's `not is_backtest` guard was already correct. File: `openclaw_agent/main.py`.

15. Auth bug fix — `BotTokenAuthentication` (2026-03-25): `authenticate()` was filtering `BotConfig.objects.filter(is_running=True)`, meaning OpenClaw got 403 whenever the bot was stopped. Token and hash were correct the whole time. Fixed by removing the `is_running=True` filter — authentication must work regardless of bot state; `is_running` is a trading state flag, not an auth gate. File: `backend/agent_api/authentication.py`.

Next task: Phase 4 — Testing + live bot. Write integration tests for agent_api endpoints. Enter real Alpaca + Anthropic keys to run a live paper trading session. Add Celery Flower monitoring service.

Known issues:
- .env still has a placeholder value for SECRET_KEY — set it to a long random string before production use.
- Alpaca and Claude API keys are set via the Settings page (/settings) after logging in — NOT via .env. `ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, and `ANTHROPIC_API_KEY` have been removed from `.env` entirely; they are user-specific credentials stored encrypted in the DB and delivered to OpenClaw per-cycle via the bot-config API.
- FIELD_ENCRYPTION_KEY is set to a generated value. Do not rotate it after API keys have been saved — it will make existing encrypted keys unreadable.
- OPENCLAW_BOT_TOKEN in .env must match the bcrypt hash in BotConfig.token_hash. If they diverge, run `portfolio_service.rotate_bot_token(portfolio)` in Django shell to regenerate, then update .env and restart openclaw. Note: a 403 on startup is NOT necessarily a token mismatch — it was historically caused by `BotTokenAuthentication` filtering `is_running=True` (fixed in item 15). Verify `is_running` state before rotating the token.
- Django runs under daphne (ASGI) — `python manage.py runserver` will not serve WebSockets.
- Settings page and BotConfig page both call PUT (not PATCH) — matches their Django views.
- recharts bundle adds ~350 kB to JS output. Consider lazy-loading the Dashboard chart if load time becomes an issue.
- All services run inside Docker. Never run `npm` or `python` commands directly on the Windows host — use `docker compose exec` instead. Examples:
  - `docker compose exec django python manage.py migrate`
  - `docker compose exec django python manage.py shell`
  - `docker compose exec frontend npm install <package-name>`
  - The frontend dev server and all node_modules live inside the container; `node_modules` is intentionally absent from the Windows host to avoid Linux/Windows binary conflicts (rollup, esbuild, etc.).

---

## Architecture Rules

- Django and OpenClaw are separate processes. They communicate only via HTTP (Django's internal agent API).
- OpenClaw never touches the Django database. It only POSTs results to Django endpoints.
- WebSocket updates flow: Celery task → Django Channels → React frontend.
- All Alpaca API calls go through `backend/portfolios/services/alpaca_service.py`. Never call Alpaca directly from views or OpenClaw.
- Encryption/decryption of API keys happens only in `backend/users/services/key_service.py`.
- **Credential delivery:** Alpaca and Claude API keys are stored encrypted per-user in the Django DB. `BotConfigReadSerializer` decrypts them and includes them in the `GET /api/agent/bot-config/` response. OpenClaw reads credentials from this response per-cycle — never from environment variables. Transit is internal Docker network only.
- **Alpaca SDK env-var fallback trap:** The Alpaca SDK silently falls back to `APCA_API_KEY_ID` / `APCA_API_SECRET_KEY` env vars when empty strings are passed as credentials. `_decrypt_user_keys()` in `alpaca_service.py` guards against this by raising `ValueError` if either key is blank before the SDK is ever called.
- **Market status is authoritative from Alpaca:** Never compute market open/closed from local UTC weekday/time — this breaks on holidays, early closes, and DST. Always use `is_market_open(portfolio)` → Alpaca `get_clock()`. `market_open` is included in `GET /api/agent/bot-config/` so OpenClaw can check it without a second API call. Frontend polls `GET /api/portfolio/market-status/` every 60s.

---

## Common Failure Modes to Avoid

| Mistake | Correct approach |
|---|---|
| Storing API keys as plaintext | Always encrypt with Fernet via `key_service.py` |
| Calling Alpaca from a view | Call via `alpaca_service.py` from a service function |
| OpenClaw reading Django DB | OpenClaw only receives data Django sends it via API |
| N+1 queries in portfolio views | Use `select_related('positions', 'trades')` |
| Hardcoding tickers or strategies | Always read from BotConfig model |
| Exposing API keys in serializers | Use write-only SerializerMethodFields |
| Running bot during market closed hours | Check market hours in Celery task before scheduling |
| Passing empty strings to Alpaca SDK | SDK falls back to env vars silently — use `_decrypt_user_keys()` which raises on blank keys |
| Adding `ANTHROPIC_API_KEY` / `ALPACA_API_KEY` / `ALPACA_SECRET_KEY` to .env | These are user-specific. They go through Settings UI → DB (encrypted) → `BotConfigReadSerializer` → OpenClaw per-cycle. They must NOT be in .env. |
| Computing market open/closed from local UTC weekday | Use `is_market_open(portfolio)` → Alpaca `get_clock()`. Local calculations break on holidays and DST. |
| Adding `isMarketHours()` or `_is_market_hours()` anywhere | These were deleted. Market status flows from Alpaca clock via `market_open` in bot-config and market-status responses. |
| Using `market_data.fetch()` during a backtest | Use `fetch_historical(ticker, ..., as_of_date=sim_date)` — live fetch would use today's data, not the simulated date's data. |
| Routing backtest submit-decision to real Alpaca | `SubmitDecisionView` checks `get_active_backtest()` BEFORE the circuit breaker. Backtest path creates `BacktestTrade` only. |
| Computing the next trading day with local weekday math | Use `alpaca_service.get_trading_calendar()` — authoritative for US holidays. `advance_backtest` uses this. |
| Starting a backtest without Alpaca keys | `start_backtest()` validates `alpaca_key_is_set` upfront and raises `ValueError`. |
| Filtering `BotConfig.objects.filter(is_running=True)` in auth | Auth checks all BotConfigs — `is_running` state is irrelevant to token validation. A stopped bot must still be able to authenticate. |
| Using `schedule.do(run_cycle)` to trigger trading cycles | `schedule` discards return values — `backtest_turbo` can never update from a scheduler callback. Use a manual `time.monotonic()` timer and call `run_cycle` directly to capture `(bool, float)`. |

---

## Knowledge Base Index (Tier 3)

Retrieve these on demand when working in the relevant area:

| Document | When to retrieve |
|---|---|
| `docs/knowledge-base/architecture.md` | System design questions, adding new subsystems |
| `docs/knowledge-base/api-key-security.md` | Any API key handling |
| `docs/knowledge-base/trading-strategies.md` | Modifying strategy logic in skills or services |
| `docs/knowledge-base/openclaw-integration.md` | Modifying skills or the agent API |
| `docs/knowledge-base/database-schema.md` | Adding/changing models or queries |
| `docs/knowledge-base/alpaca-api.md` | Any Alpaca API interaction |
| `docs/knowledge-base/backtest-engine.md` | Bot Replay / backtest architecture and failure modes |

---

## Environment Variables

Required in `.env` — never commit this file:
```
SECRET_KEY=
DATABASE_URL=
REDIS_URL=
FIELD_ENCRYPTION_KEY=
ALPACA_BASE_URL=https://paper-api.alpaca.markets
OPENCLAW_BOT_TOKEN=
```

No longer required in `.env` (set via Settings page UI instead):
```
# ANTHROPIC_API_KEY  — stored encrypted per-user in DB
# ALPACA_API_KEY     — stored encrypted per-user in DB
# ALPACA_SECRET_KEY  — stored encrypted per-user in DB
```

---

## Dev Startup

All services via Docker — the only supported way to run the project:
```bash
docker compose up -d
```
Frontend dev server runs at http://localhost:5173 (hot reload via volume mount inside container).
Django/Daphne at http://localhost:8000. Admin at http://localhost:8000/admin/.

Stop openclaw during dev to avoid burning API credits:
```bash
docker compose stop openclaw
```

Run Django management commands or install npm packages:
```bash
docker compose exec django python manage.py migrate
docker compose exec django python manage.py shell
docker compose exec frontend npm install <package-name>
```

**Do not run `npm` or `python` directly on the Windows host.** `node_modules` is managed inside the container (named Docker volume `frontend_node_modules`) and is intentionally absent from the Windows filesystem.

---

## If You're Stuck

1. Check the relevant Tier 3 knowledge base document first
2. Check the trigger table above and invoke the correct specialist agent
3. If the domain has no knowledge base document yet, create one before proceeding
4. If the same explanation is needed twice across sessions, it belongs in a knowledge base document
