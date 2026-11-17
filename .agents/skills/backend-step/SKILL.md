---
name: backend-step
description: How agy builds a backend step of ROADMAP.md (steps marked A-be). Use when your prompt names a step id such as P1.7 and asks for backend code.
---

# Backend step (agy)

You implement **one step** of `ROADMAP.md`, only the ones marked `A-be`. The owner approved this in decision D7. Claude Code writes the step brief; you follow it.

## Read first

1. The step row in `ROADMAP.md` and the step brief (goal, the one folder you may touch, the `Protocol` or contract, the required tests).
2. `.claude/rules/architettura.md`, `service.md`, `rest.md`, `model.md`, `database.md`, `code-style.md` and `testing.md`. They are the backend rules; you follow them exactly even though they live in `.claude/`.
3. The contract `contracts/P<phase>.<n>.openapi.json` if the step has endpoints. Routes must match it (paths, methods, status codes, schemas). Never edit a contract: report a needed change.

## Order of work (test first, always)

1. **Test plan.** Write the test plan table of `docs/templates/step-report.template.md` (kinds and minimums are in `.claude/rules/testing.md`, section "Test plan before code"). If the brief already has failing tests, read them and add what is missing.
2. **Write the tests.** Run them. They must fail for the right reason (missing function, 404 on a missing route), not because of a typo or an import error. Keep the failing output as red evidence.
3. Commit the tests alone: `test(<scope>): <step> failing tests`.
4. **Implement** the smallest code that makes them pass. Never weaken, skip or delete a test; if a test looks wrong, stop and report why.
5. Run `uv run ruff check . && uv run ruff format --check .`, `uv run mypy --strict app`, `uv run pytest` from `backend/`. All green.
6. Commit the implementation: `feat(<scope>): <step> <what>`.

## Boundaries

- Touch only the folder named in the brief and the tests next to it. Never edit `frontend/`, `contracts/`, `.claude/`, `GEMINI.md` or `ROADMAP.md`. Anything outside the folder is a report to Claude, not a change.
- Never open another section's database; never add a table, a dependency or a `Protocol` the brief does not name.
- ML libraries in code and tests are the real ones (see `testing.md`); no fake `torch`.
- Never run model-written code outside the sandbox of decision D3.

## Deliver

Fill `docs/steps/P<phase>.<n>.md` from `docs/templates/step-report.template.md`: the test plan, the red evidence, the endpoints table, the C3 component diagram of what you built, the checks you ran with their real output, and the files touched. Claude reviews the diff against the brief; a step that touches files outside its folder is rejected.
