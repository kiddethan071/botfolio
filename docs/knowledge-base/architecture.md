# Architecture — Knowledge Base

## System Diagram

```
Browser (React)
     │  HTTP + WebSocket
     ▼
Django (port 8000)
  ├── REST API (DRF)
  ├── Django Channels (WebSocket)
  └── Celery task queue
         │  HTTP POST (internal)        │  Redis
         ▼                              ▼
    OpenClaw Agent               Celery Worker
         │  HTTP (market data)
         ▼
  Alpaca Data API / yfinance
         │
         │  (OpenClaw POSTs decision back to Django)
         ▼
    Django: /api/agent/submit-decision/
         │
         ▼
  Django executes trade via Alpaca Paper API
```

---

## Process Boundaries

| Process | Runs where | Can access |
|---|---|---|
| Django web server | `django` container | PostgreSQL, Redis, Alpaca Paper API |
| Celery worker | same container, separate process | PostgreSQL, Redis |
| Django Channels | same process as web server | Redis (channel layer) |
| OpenClaw agent | `openclaw` container | Django internal API only |

**Critical rule:** OpenClaw has zero database credentials. It cannot read or write PostgreSQL. The only channel between OpenClaw and data is HTTP to/from Django.

---

## Communication Contracts

### Django → OpenClaw
Django does **not** call OpenClaw. OpenClaw is cron-driven and initiates all contact.

### OpenClaw → Django
OpenClaw calls exactly one Django endpoint:
- `POST /api/agent/submit-decision/` — authenticated with bot token (Bearer header)

OpenClaw reads bot configuration by calling:
- `GET /api/agent/bot-config/` — authenticated with bot token

### Django → Alpaca
All Alpaca calls go through `backend/portfolios/services/alpaca_service.py`. No other file may call the Alpaca SDK or make HTTP requests to Alpaca domains.

### WebSocket flow
```
Celery task completes trade
  → publishes event to Redis channel layer
    → Django Channels consumer pushes to browser WebSocket
      → React updates activity feed
```

---

## Django App Structure

| App | Owns |
|---|---|
| `users` | User model, auth endpoints, API key management, `key_service.py` |
| `portfolios` | Portfolio, BotConfig, Trade, AgentDecision, BotPauseLog models; Alpaca sync; Celery tasks |
| `agent_api` | Internal endpoints for OpenClaw; bot token auth; circuit breaker middleware |

---

## Adding a New Subsystem

1. Decide which app owns it (or create a new app if truly orthogonal).
2. Add models to that app's `models.py`, generate migration.
3. Add service functions to `services/`, with unit tests.
4. Add serializers and views.
5. Wire URLs into `botfolio/urls.py`.
6. If it crosses a trust boundary (e.g., new external API), update `architecture.md` and the agent trigger table in `CLAUDE.md`.
