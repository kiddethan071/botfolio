# Database Schema — Knowledge Base

## Model Map

```
User (AbstractUser)
 └── Portfolio (FK: user)
      ├── BotConfig (OneToOne: portfolio)
      ├── Trade (FK: portfolio)
      ├── AgentDecision (FK: portfolio)
      └── BotPauseLog (FK: portfolio)
```

---

## User

Extends `AbstractUser`. All standard Django auth fields plus:

| Field | Type | Notes |
|---|---|---|
| `alpaca_api_key_encrypted` | TextField | Fernet ciphertext. Blank if not set. |
| `alpaca_secret_key_encrypted` | TextField | Fernet ciphertext. Blank if not set. |
| `claude_api_key_encrypted` | TextField | Optional. Falls back to app default if blank. |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

Never access encrypted fields directly in views. Always go through `key_service.py`.

---

## Portfolio

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `user` | FK → User | on_delete=CASCADE |
| `name` | CharField(100) | display name |
| `starting_capital` | DecimalField(12,2) | set once at creation |
| `current_cash` | DecimalField(12,2) | synced from Alpaca |
| `total_value` | DecimalField(12,2) | cash + open position values |
| `is_active` | BooleanField | one active portfolio per user enforced at service layer |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

---

## BotConfig

OneToOne with Portfolio — one config per portfolio.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `portfolio` | OneToOneField → Portfolio | on_delete=CASCADE |
| `risk_level` | CharField | choices: conservative / moderate / aggressive |
| `strategy` | CharField | choices: momentum / moving_average / rsi |
| `watchlist` | JSONField | list of ticker strings e.g. ["AAPL","TSLA"] |
| `max_position_size_pct` | DecimalField(5,2) | max % of portfolio per single position |
| `stop_loss_pct` | DecimalField(5,2) | auto stop-loss threshold |
| `is_running` | BooleanField | whether bot cron is active |
| `last_run_at` | DateTimeField | nullable |
| `token_hash` | CharField(128) | bcrypt hash of bot auth token |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

Risk level defaults:
- conservative: max 5%, stop loss 3%
- moderate: max 10%, stop loss 5%
- aggressive: max 20%, stop loss 8%

---

## Trade

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `portfolio` | FK → Portfolio | on_delete=CASCADE |
| `ticker` | CharField(10) | |
| `action` | CharField | choices: buy / sell |
| `quantity` | DecimalField(12,4) | fractional shares |
| `price_at_execution` | DecimalField(12,4) | |
| `executed_at` | DateTimeField | |
| `alpaca_order_id` | CharField(64) | Alpaca's order ID |
| `bot_reasoning` | TextField | plain English from OpenClaw |
| `was_auto_approved` | BooleanField | False = went through approval queue |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

---

## AgentDecision

Pending approval queue — used when risk_level=conservative or moderate with low confidence.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `portfolio` | FK → Portfolio | on_delete=CASCADE |
| `ticker` | CharField(10) | |
| `action` | CharField | choices: buy / sell |
| `quantity` | DecimalField(12,4) | |
| `confidence` | CharField | choices: low / medium / high |
| `reasoning` | TextField | plain English from OpenClaw |
| `suggested_at` | DateTimeField | auto_now_add |
| `status` | CharField | choices: pending / approved / rejected / expired |
| `resolved_at` | DateTimeField | nullable — set when status changes from pending |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

Pending decisions expire after 24 hours (handled by Celery beat task in Phase 2).

---

## BotPauseLog

Circuit breaker audit log. Written by Django middleware, never by OpenClaw.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `portfolio` | FK → Portfolio | on_delete=CASCADE |
| `reason` | CharField | choices: rate_limit / position_limit / repeated_ticker |
| `detail` | TextField | human-readable explanation |
| `paused_at` | DateTimeField | auto_now_add |
| `resumed_at` | DateTimeField | nullable |
| `created_at` | DateTimeField | auto_now_add |
| `updated_at` | DateTimeField | auto_now |

---

## Query Conventions

Always use `select_related` / `prefetch_related` — never trigger N+1.

```python
# Portfolio list with related config
Portfolio.objects.select_related('botconfig').filter(user=request.user)

# Trade history with portfolio
Trade.objects.select_related('portfolio').filter(portfolio__user=request.user)

# Pending decisions
AgentDecision.objects.select_related('portfolio__user').filter(
    portfolio__user=request.user, status='pending'
)
```
