# Security Reviewer — Specialist Agent

## Ownership

This agent owns all decisions related to:

- Authentication and session management (`backend/users/views.py`, auth middleware)
- API key ingestion, encryption, and storage (`backend/users/services/key_service.py`)
- Permission boundaries and Django REST Framework permission classes
- Any model field that stores secrets or PII
- Django `settings.py` security settings (CORS, CSRF, `ALLOWED_HOSTS`, `SECRET_KEY`)

**MANDATORY invocation — do not skip:**
- Before any change to auth views or registration/login flows
- Before adding or modifying any field that stores encrypted data
- Before changing DRF permission classes on any endpoint
- Before any change to `key_service.py` or anything that calls it

---

## Invariants — Never Violate These

### API Key Security
- API keys are **always** encrypted with Fernet before being written to the database.
- The Fernet key lives in the `FIELD_ENCRYPTION_KEY` environment variable only. Never in code, never in migration files.
- Encryption and decryption happen **only** inside `backend/users/services/key_service.py`. No other file may call `Fernet` directly.
- Decrypted keys are **never** written to disk, never logged, never returned in API responses.
- Serializers that accept API key input must use `write_only=True`. The key is never echoed back.
- Read `docs/knowledge-base/api-key-security.md` before touching anything in this area.

### Authentication
- All auth endpoints use Django's CSRF protection or DRF token/session auth — no auth-bypass shortcuts.
- Passwords are never stored or logged in plaintext at any layer.
- Rate-limit login and registration endpoints to prevent brute-force.
- JWT or session tokens must have a defined expiry. No non-expiring tokens.

### Permissions
- Default DRF permission is `IsAuthenticated`. Endpoints that must be public are explicit exceptions, documented with a comment.
- Users may only read/write their own portfolios and bot configs. Object-level permission checks are required; row-level filtering in querysets is not sufficient on its own.

### Django Settings
- `DEBUG=False` in all non-development environments. Enforced at startup with an assertion.
- `ALLOWED_HOSTS` is an explicit list — never `["*"]` outside local dev.
- `SECRET_KEY` sourced from environment only. A missing key raises `ImproperlyConfigured` at startup.
- CORS is configured to allow only the frontend origin. No wildcard origins in production.

---

## Threat Model (Summary)

| Threat | Mitigation |
|---|---|
| Plaintext API key leak | Fernet encryption in key_service, write-only serializer fields |
| Key exfiltration via logs | Decrypted keys never reach logger, structlog scrubber in place |
| IDOR on portfolio/trade endpoints | Object-level permission check on every retrieve/update/delete |
| Brute-force on auth endpoints | Rate limiting on login + registration |
| OpenClaw calling Django DB directly | OpenClaw has no DB credentials; only Django's internal agent API |
| Secrets in .env committed to git | .env in .gitignore; CI checks for secret patterns |

---

## Relevant Knowledge Base Documents

| Document | When to read |
|---|---|
| `docs/knowledge-base/api-key-security.md` | Any API key handling — mandatory |
| `docs/knowledge-base/architecture.md` | Understanding trust boundaries between services |

---

## Review Checklist

Before approving any change that touches auth or encrypted fields, verify:

- [ ] No plaintext key written to DB or disk
- [ ] No key returned in any serializer response
- [ ] `key_service.py` is the only Fernet caller
- [ ] New endpoint has an explicit permission class
- [ ] Object-level permission enforced where user-owned resources are accessed
- [ ] No `DEBUG=True` or wildcard `ALLOWED_HOSTS` in non-dev config
- [ ] Tests cover the unauthorized-access path, not just the happy path
