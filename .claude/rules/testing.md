---
paths:
  - "backend/**/test_*.py"
  - "backend/tests/**"
  - "frontend/**/*.test.ts"
  - "frontend/**/*.test.tsx"
---

# Testing Rules

## Test first

- Write the test first and watch it fail for the right reason; then write the code that makes it pass.
- !IMPORTANT: never weaken, skip or delete a test to make it pass. If a test is wrong, say why in the PR.
- A bug fix starts with a test that reproduces the bug.

## Naming

- Names read as a sentence: `test_<function>_given_<condition>_<expected_outcome>`
  (e.g. `test_get_session_given_other_owner_returns_none`).
- Frontend: `describe('<Component>')` + `it('<observable behaviour>')`.
- One behaviour per test; assert on outcomes, not on implementation details.

## Backend (pytest)

- `pytest` (with `pytest-asyncio` where async code is used); API tests use Flask's `test_client()` against the app.
- Database tests run against a real PostgreSQL test database per section (`TEST_FIT_DATABASE_URL`, `TEST_SUITE_DATABASE_URL`). Never against a production or shared database.
- Each test creates its own data through factory helpers in the feature's `tests/` folder and cleans up (transaction rollback per test).
- NEVER mock the database or the service under test. Mock only external services (Hugging Face Hub, engine binaries, email) at their client boundary.

## Required cases for every endpoint

- happy path with the documented status code;
- invalid body / query → 422;
- unknown id → 404;
- not authenticated → 401;
- **another user's data → 404 (Fit) / 403 without the permission (Suite)**;
- Suite: a role without the permission is refused, a role with it is allowed.

## Frontend (Vitest + Testing Library)

- Test what the user sees and does (`getByRole`, `userEvent`), not component internals.
- Mock the network at the `fetch` boundary with responses taken from the phase's contract.
- Forms: test validation messages and that the submit sends the contract's payload.

## Before declaring done

- Backend: `ruff check`, `mypy --strict`, `pytest` all green.
- Frontend: `eslint`, `tsc --noEmit`, `vitest run` all green.
- Report the commands you ran and their result; never claim a pass you did not run.
