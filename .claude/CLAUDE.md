# TailorAI

QuantLab (Jira project TAILOR), built by the software factory. Python Flask backend + React, HTML, CSS, Tailwind frontend, as in the approved C4 model.

> **Draft note:** the scaffold does not exist yet. The tools and commands below are the intended ones; the first scaffold ticket must create them and update this file if anything differs.

## Environment

- Backend: Python 3.12+, `uv` for dependencies, Flask, SQLAlchemy 2.0 + Alembic, PostgreSQL (one DB per section), Redis.
- Frontend: `pnpm`, React 18, HTML, CSS, Tailwind CSS, TypeScript strict, Vite, shadcn/ui.
- Contracts: `contracts/<KEY>.openapi.json`.

## Commands

```bash
# Backend (from backend/)
uv run flask --app app.main run --debug       # dev server
uv run pytest                                   # tests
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
- `architettura.md` — stack, sections and databases, auth, layout, layering, architectural style, SOLID, design patterns, APIs for the frontend, general rules (always loaded)

The frontend agent (Gemini) reads `GEMINI.md` in the repo root, not these rules: if you change an API convention, update `GEMINI.md` too.
- `code-style.md` — Python and TypeScript style, errors, comments
- `database.md` — SQLAlchemy models, one DB per section, Alembic migrations
- `model.md` — SQLAlchemy models vs Pydantic schemas
- `service.md` — service functions, owner isolation, errors, transactions
- `rest.md` — Flask blueprints, auth decorators/helpers, status codes
- `testing.md` — pytest and Vitest, required cases, done checklist
- `frontend.md` — React structure, data, UI, accessibility
