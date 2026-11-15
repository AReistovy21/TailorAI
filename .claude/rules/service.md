---
paths:
  - "backend/app/**/service.py"
---

# Service Rules

## Function naming

| Operation   | Signature                                                | Returns          |
|-------------|----------------------------------------------------------|------------------|
| List        | `list_<models>(session, owner_id)`                       | `list[Model]`    |
| Get one     | `get_<model>(session, owner_id, id)`                     | `Model \| None`  |
| Create      | `create_<model>(session, owner_id, data)`                | `Model`          |
| Update      | `update_<model>(session, owner_id, id, data)`            | `Model`          |
| Delete      | `delete_<model>(session, owner_id, id)`                  | `None`           |

Plain async functions are fine; use a class only when it holds real state.

## Owner isolation

- !IMPORTANT: every query on user-owned data filters by `owner_id`. Never read or change a row by id alone.
- Suite services receive the permission check already done by the router; they still filter by what the caller may see.

## Errors

- Raise domain errors from `app/core/errors`: `NotFoundError`, `ConflictError`, `PermissionDeniedError`, `InvalidReferenceError`.
- Never raise HTTP/Flask exceptions (`HTTPException`, `abort()`) from a service: services do not know about HTTP.
- Wrap unexpected database errors with context and re-raise; never return `None` to hide a failure.

## Transactions

- One unit of work per service call: commit once at the end; on error the session rolls back.
- Changes that must happen together (e.g. user + role) go in the same transaction.

## Cross-feature checks

- When a referenced row must belong to the user, call the owning feature's `get_<model>()`; do not duplicate its query. Raise `InvalidReferenceError` if it is missing.

## Security-sensitive code

- Passwords: Argon2 via the helper in `app/core/security`; never compare secrets with `==` (use `hmac.compare_digest`).
- One-time tokens (Suite → Fit bridge, invites): signed, short-lived, single use; mark them used in the same transaction that consumes them.
