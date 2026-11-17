# TailorAI

A local-first lab to run, compress and evaluate language models (quantization, LoRA, a test harness). The product has no name yet; `TailorAI` is the repository name. Python Flask backend + React, HTML, CSS, Tailwind frontend.

**What to build and in which order is in `ROADMAP.md`.** It replaces the Jira backlog and the old C4 model. Do not create Jira tickets for roadmap phases.

## Two agents, one contract

| Agent | Builds | Reads |
|-------|--------|-------|
| Claude Code (you) | `backend/`, ML jobs, adapters, contracts, backend tests | this file and `.claude/rules/` |
| Gemini / Antigravity (`agy`) | `frontend/` only | `GEMINI.md` and `.agents/skills/` |

- The handoff is `contracts/<phase-id>.openapi.json` (for example `contracts/P02.openapi.json`). Finish and test the backend of a phase and write its contract before the frontend starts.
- Never edit `frontend/` yourself unless the owner asks. Never let the frontend agent edit `backend/` or a contract.
- The frontend agent has its own skills in `.agents/skills/`; Claude's are in `.claude/skills/`. A skill that exists in both (`pr`, `tdd`, `diagnosing-bugs`, `web-design-guidelines`) must say the same thing: change both together.
- If you change an API convention, update `GEMINI.md` and `.claude/rules/frontend.md` in the same change.

### Calling `agy` from here

`agy` (Antigravity CLI) is installed on this machine. To hand a frontend task to it, run from the repo root:

```bash
agy --mode accept-edits -p "<task: phase id, the contract path, what screen to build>"
```

- Always name the phase id and the contract file in the prompt; it reads `GEMINI.md` and `.agents/skills/`.
- Use `--mode plan` first when the screen is not obvious. Never pass `--dangerously-skip-permissions`.
- Review its diff and its report yourself. It must report the frontend checks it ran.
- Untested: this hand-off has not been run end to end yet; check it on the first frontend phase.

## Environment

- Backend: Python 3.12+, `uv` for dependencies, Flask, SQLAlchemy 2.0 + Alembic, PostgreSQL, Redis. Database layout for the new product is open decision D1 in `ROADMAP.md`.
- Frontend: `pnpm`, React 18, HTML, CSS, Tailwind CSS, TypeScript strict, Vite, shadcn/ui.
- Contracts: `contracts/<phase-id>.openapi.json` (older files keep their Jira key).
- Branches: `new-scope` is the integration branch of the new product; it is merged into `main` only when the owner says so. Work on a phase happens on `feat/<phase-id>-<slug>`, branched from `new-scope`, and its PR targets `new-scope`, never `main`. Work starts from a phase of `ROADMAP.md`; there is no Jira or factory flow.

## Working in long chats

- When this conversation's context gets long (many phases, large tool outputs, or earlier details start to slip), say so and ask the owner to run `/clear` before continuing. Do not push on with a degraded context.
- Before asking, leave nothing only in the chat: update the status table in `ROADMAP.md`, commit, and give the owner the prompt to paste after the clear (phase id, branch, what is done, what is next).

## Commands

```bash
# Backend (from backend/)
uv run python -m scripts.dev                    # dev server + hardware profiler daemon
uv run flask --app app.main run --debug       # dev server only
uv run pytest                                   # tests (DB tests need TEST_SUITE_DATABASE_URL)
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict app
uv run alembic -n fit upgrade head              # Fit DB migrations
uv run alembic -n suite upgrade head            # Suite DB migrations

# Frontend (from frontend/)
pnpm dev
pnpm test                                       # vitest run
pnpm lint && pnpm exec tsc --noEmit
pnpm build
```

## Rules

Conventions live in `.claude/rules/` and load by file path:
- `architettura.md` — stack, sections, auth, layout, layering, ML adapters, long jobs, APIs for the frontend, general rules (always loaded)
- `code-style.md` — Python and TypeScript style, errors, comments
- `database.md` — SQLAlchemy models, databases, Alembic migrations
- `model.md` — SQLAlchemy models vs Pydantic schemas
- `service.md` — service functions, owner isolation, errors, transactions
- `rest.md` — Flask blueprints, auth decorators/helpers, status codes
- `testing.md` — pytest and Vitest, required cases, done checklist
- `frontend.md` — React structure, data, UI, accessibility (summary of `GEMINI.md`)
