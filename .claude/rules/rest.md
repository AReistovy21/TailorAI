---
paths:
  - "backend/app/**/router.py"
  - "backend/app/main.py"
---

# REST Router Rules

## Shape of a route

- One `APIRouter` per feature, with `prefix` and `tags`; mounted in `app/main.py` under `/api/fit/...` or `/api/suite/...`.
- Declare `response_model` and `status_code` on every route (`201` for create, `204` for delete).
- Declare the error responses the route can really return in `responses=` so the OpenAPI output matches the contract.
- Path ids are typed `uuid.UUID`; FastAPI rejects invalid ids before the handler runs.

## Dependencies

- Database session: `Depends(get_fit_session)` or `Depends(get_suite_session)` — never both in one route.
- Current user: `Depends(current_fit_user)` / `Depends(current_suite_user)`.
- Suite permissions: `Depends(require_permission("<resource>:<action>"))` on every Suite route that reads or changes protected data.
- !IMPORTANT: every route is authenticated unless the ticket explicitly says it is public (sign-up, login, health).

## Status codes

| Situation                          | Status |
|------------------------------------|--------|
| Not authenticated                  | 401    |
| Authenticated but no permission    | 403    |
| Resource missing or not the user's | 404    |
| Body / query validation failed     | 422    |
| Business rule violated (conflict)  | 409    |

- Return 404 (not 403) for another user's Fit resource, so ids cannot be probed.

## What a route does

1. Receive the validated schema and dependencies.
2. Call one service function, passing the current user's id.
3. Return a response schema.

- NEVER put business logic or queries in a router.
- Map service errors to HTTP in one exception handler (`app/core/errors`), not with `try/except` in every route.
