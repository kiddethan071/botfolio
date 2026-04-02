# API Key Security — Knowledge Base

> Read this before touching anything in `users/`, `portfolios/`, or `agent_api/` that involves API keys.

---

## Storage Model

All user API keys (Alpaca paper trading key, Alpaca secret, optional Claude key) are stored **encrypted at rest** in PostgreSQL. The ciphertext lives in `TextField` columns. The columns are named with an `_encrypted` suffix to make their nature obvious in code review.

| Column | Model | Notes |
|---|---|---|
| `alpaca_api_key_encrypted` | `User` | Alpaca paper trading API key |
| `alpaca_secret_key_encrypted` | `User` | Alpaca paper trading secret |
| `claude_api_key_encrypted` | `User` | Optional; falls back to app default |

---

## Encryption Mechanism

**Algorithm:** Fernet (AES-128-CBC + HMAC-SHA256), from the `cryptography` package.

**Key source:** `FIELD_ENCRYPTION_KEY` environment variable only. Never hardcoded. Never in migrations. A missing key raises `ImproperlyConfigured` at startup.

**One place for encryption/decryption:** `backend/users/services/key_service.py`

```python
# The ONLY two functions that touch Fernet in the entire codebase:
encrypt_api_key(plaintext: str) -> str      # returns base64 ciphertext
decrypt_api_key(ciphertext: str) -> str     # returns plaintext — HANDLE WITH CARE
```

No other file may import `Fernet` directly. If you need to encrypt or decrypt a key, call `key_service`.

---

## Rules — All Mandatory

1. **Encrypt before write.** Call `key_service.encrypt_api_key()` before assigning to any `_encrypted` field. Never write a plaintext key to a model field.

2. **Decrypt only at call time.** Call `key_service.decrypt_api_key()` immediately before passing the key to an external API call. Do not cache the decrypted value in a variable beyond the scope of the call.

3. **Never log.** Decrypted keys must never appear in any log statement, Sentry event, print(), or exception message. Use `structlog` with a scrubber that strips any field named `*key*` or `*secret*`.

4. **Never return in responses.** Serializers that accept key input use `write_only=True`. The serializer `to_representation()` must never include an `*_encrypted` field or any decrypted value. Show only the last 4 characters for UI confirmation — compute this in the service, not the serializer.

5. **Never write to disk.** Decrypted keys must not appear in any file: not in logs, not in debug output, not in test fixtures.

6. **Validate on save — paper trading only.** When a user saves Alpaca keys, call `alpaca_service.validate_paper_keys()` which attempts to authenticate against the **paper** endpoint only. Reject keys that authenticate against the live trading endpoint.

7. **Per-portfolio bot tokens** are separate from user API keys. They are stored as bcrypt hashes (`BotConfig.token_hash`). Never store them in plaintext.

---

## Fernet Key Generation

To generate a valid `FIELD_ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

The output is a 44-character base64 string. Put it in `.env` and nowhere else.

---

## Testing API Key Code

- Unit tests for `key_service.py` use a test Fernet key set in `setUp()`. Never use the production key.
- Tests must cover: encrypt → store → retrieve → decrypt round-trip, and confirm that the stored ciphertext differs from plaintext.
- Never commit real API keys in test fixtures. Use obviously fake strings like `ALPACA_TEST_KEY_AAAA`.

---

## Credential Delivery to OpenClaw

OpenClaw never reads API keys from environment variables. The full delivery path:

1. User enters keys on the **Settings page** → Django encrypts with Fernet → stored in `User` model (`_encrypted` fields)
2. `BotConfigReadSerializer` decrypts them via `key_service.decrypt_api_key()` in `get_alpaca_api_key()` / `get_alpaca_secret_key()` / `get_anthropic_api_key()` SerializerMethodFields
3. Decrypted values are included in the `GET /api/agent/bot-config/` response (internal Docker network only — never exposed externally)
4. OpenClaw's `trade_orchestrator.run()` extracts them from the `bot_config` dict, validates non-empty, builds `anthropic.Anthropic` per-cycle, and passes Alpaca keys to the market-data skill
5. Keys exist in memory only for the duration of the cycle — they are never written to disk, never logged, never stored in OpenClaw's container

**The `.env` file does not contain `ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, or `ANTHROPIC_API_KEY`.**
These were removed because they are user-specific credentials, not application-level secrets.
If you see these in `.env`, remove them — they are unused and misleading.

---

## Common Mistakes

| Mistake | Correct approach |
|---|---|
| `user.alpaca_api_key = request.data['key']` | `user.alpaca_api_key_encrypted = encrypt_api_key(request.data['key'])` |
| `logger.info(f"Using key {api_key}")` | Never log the key at all |
| `return {'alpaca_key': user.alpaca_api_key_encrypted}` | Return only `{'alpaca_key_set': True, 'alpaca_key_last4': '...' }` |
| `Fernet(settings.FIELD_ENCRYPTION_KEY)` in a view | Import and call `key_service.encrypt_api_key()` instead |
