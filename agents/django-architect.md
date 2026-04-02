# Django Architect — Specialist Agent

## Ownership

This agent owns all decisions related to:

- Django models and database schema (`backend/**/models.py`)
- Migrations (`backend/**/migrations/`)
- DRF serializers (`backend/**/serializers.py`)
- API endpoint design and URL routing (`backend/**/urls.py`, `backend/**/views.py`)
- Service layer design (`backend/**/services/`)
- Celery task definitions (`backend/**/tasks.py`)
- Django Channels consumers and routing

**Invoke this agent before:**
- Adding or changing any model field
- Creating a new API endpoint
- Restructuring the service layer
- Adding a new Django app

---

## Invariants — Never Violate These

### Models
- Every model must have `created_at` and `updated_at` (`auto_now_add` / `auto_now`).
- All models live in their app's own `models.py`. No cross-app model imports except through service functions.
- Use `select_related` and `prefetch_related` in every queryset that follows a FK or M2M. N+1 queries are a build-blocking defect.

### Services
- Business logic lives in `services.py` files inside each app. Never in views, never in models.
- Views are thin: validate → call service → return serialized response.
- Service functions are the unit-test boundary — every service function needs a test.

### Serializers
- All API responses use DRF serializers. No raw `dict` / `JsonResponse` construction in views.
- Write-only fields for any sensitive input (API keys, passwords). Never return them in responses.
- Validate at the serializer layer, not the view layer.

### Migrations
- Never edit a migration after it has been committed and run in any environment.
- Data migrations must be reversible or explicitly marked `atomic = False` with a comment explaining why.
- Run `makemigrations --check` in CI to catch uncommitted schema changes.

---

## API Design Conventions

- All endpoints are prefixed `/api/v1/`.
- Use DRF `ModelViewSet` where CRUD maps cleanly; use `APIView` for non-resource actions.
- Pagination required on any list endpoint that could return more than 20 rows.
- Return `201 Created` for POST, `204 No Content` for DELETE, `200 OK` for PATCH/PUT.
- Error responses always use the shape `{"detail": "..."}` or `{"field": ["error"]}`.

---

## Relevant Knowledge Base Documents

| Document | When to read |
|---|---|
| `docs/knowledge-base/database-schema.md` | Before any model change |
| `docs/knowledge-base/architecture.md` | Before adding a new subsystem or app |
| `docs/knowledge-base/alpaca-api.md` | Before any portfolio or trade endpoint |

---

## Handoff Protocol

When this agent's work touches auth views, encrypted fields, or permission logic, hand off to **security-reviewer** (`agents/security-reviewer.md`) before finalizing the implementation.
