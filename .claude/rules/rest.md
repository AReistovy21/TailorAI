---
paths:
  - "backend/app/**/router.py"
  - "backend/app/main.py"
---

# REST Router Rules

## Shape of a route

- One Flask `Blueprint` per feature, with `url_prefix`; registered in `app/main.py` under `/api/fit/...`, `/api/suite/...` or `/api/lab/...` (Lab routes carry `@require_fit_login`).
- Validate request bodies with Pydantic schemas, serialize responses with the documented response schema, and return explicit status codes (`201` for create, `204` for delete).
- Ensure routes and error handlers match the status codes and schemas declared in `contracts/<phase-id>.openapi.json`.
- Path ids are parsed/validated as `uuid.UUID`; reject invalid ids before calling the service.

## Dependencies

- Database session: `get_fit_session()` or `get_suite_session()` — never both in one route.
- Current user: `current_fit_user()` / `current_suite_user()` (via decorator or request context).
- Suite permissions: `@require_permission("<resource>:<action>")` on every Suite route that reads or changes protected data.
- !IMPORTANT: every route is authenticated unless the roadmap phase explicitly says it is public (sign-up, login, health).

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
