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

## Test plan before code

Applies to every step of `ROADMAP.md`, whoever builds it (Claude Code or `agy`). Before writing any implementation:

1. **Write the test plan** (the table in `docs/templates/step-report.template.md`): one row per test, with its kind and what it proves.
2. **Pick the kinds the step needs; each has a minimum:**
   - *Pure function:* hand-computed cases (inputs and expected outputs worked out on paper, not copied from the code), plus the boundary and the "unknown / missing data" case.
   - *Endpoint:* every case of "Required cases for every endpoint" below.
   - *Contract:* the routes match `contracts/<step>.openapi.json` (paths, methods, status codes, response shape); `tests/test_contracts.py` style.
   - *Adapter / `Protocol` implementation:* the shared `Protocol` test runs against the real adapter and against the fake used elsewhere, so both behave alike; plus one smoke test with the real external binary or library, skipped with an explicit reason when the hardware is missing.
   - *Job / SSE stream:* order of events, final `done` or `error` event, cancel.
   - *Security-sensitive code* (downloads, tokens, hashes, sandbox, sessions): a test for the attack, not only the happy path (wrong SHA-256, expired token, path outside the data directory).
   - *Frontend:* what the user sees and does, with the network mocked from the contract, including 401/403/404/422.
3. **Run the tests and keep the failing output** (red evidence). They must fail for the right reason, not for an import error or a typo.
4. **Commit the tests first** (`test(<scope>): ...`), then the implementation in a second commit. The step report (`docs/steps/<step>.md`) records the plan, the red evidence and the final green run.

## Naming

- Names read as a sentence: `test_<function>_given_<condition>_<expected_outcome>`
  (e.g. `test_get_session_given_other_owner_returns_none`).
- Frontend: `describe('<Component>')` + `it('<observable behaviour>')`.
- One behaviour per test; assert on outcomes, not on implementation details.

## Backend (pytest)

- `pytest` (with `pytest-asyncio` where async code is used); API tests use Flask's `test_client()` against the app.
- Database tests run against a real PostgreSQL test database per section (`TEST_FIT_DATABASE_URL`, `TEST_SUITE_DATABASE_URL`). Never against a production or shared database.
- Each test creates its own data through factory helpers in the feature's `tests/` folder and cleans up (transaction rollback per test).
- NEVER mock the database or the service under test. Mock only network services (Hugging Face Hub, email) and external binaries that are not Python libraries (`nvidia-smi`, llama.cpp executables) at their client boundary.
- !IMPORTANT: code that uses an LLM or ML library (PyTorch, transformers, llama-cpp-python, and so on) and its tests use the **real library**, declared as a dependency (an extra in `pyproject.toml` when it is heavy). Never write a fake module such as `ModuleType("torch")`, and never an "if available" fallback in the code just to keep tests light. Use tiny inputs (small tensors, a tiny model) so the test stays fast; skip only what truly needs hardware (CUDA), with an explicit skip reason, and run it on a machine that has the hardware before declaring done.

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
