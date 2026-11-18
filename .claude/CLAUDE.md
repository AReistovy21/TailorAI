# TailorAI

A local-first lab to run, compress and evaluate language models (quantization, LoRA, a test harness). The product has no name yet; `TailorAI` is the repository name. Python Flask backend + React, HTML, CSS, Tailwind frontend.

**What to build and in which order is in `ROADMAP.md`.** It replaces the Jira backlog and the old C4 model. Do not create Jira tickets for roadmap phases.

## Two agents, one contract

| Agent | Builds | Reads |
|-------|--------|-------|
| Claude Code (you) | Lead: contracts, step briefs, failing tests, core abstractions, every security-sensitive step, review; `backend/` steps marked `C` | this file and `.claude/rules/` |
| Claude subagent `implementatore` (Sonnet) | `backend/` steps marked `A-be` and, when the owner asks, `frontend/` code; parallel, one worktree each (see Model roles) | this file, `.claude/rules/`, the step brief |
| Gemini / Antigravity (`agy`), backend | `backend/` steps marked `A-be` only when the owner asks for `agy` (decision D7 stays valid, but Sonnet implementers are the default) | `GEMINI.md`, `.agents/skills/backend-step`, and the backend rules in `.claude/rules/` |
| Gemini / Antigravity (`agy`), frontend | `frontend/` steps marked `A-fe` | `GEMINI.md` and `.agents/skills/` |

- The backend-to-frontend handoff is `contracts/<step-id>.openapi.json` (for example `contracts/P01.4.openapi.json`; older files keep their name). Finish and test the backend steps and write their contracts before the frontend starts.
- **Step protocol:** for each step you write the step brief (folder, `Protocol` or contract, test plan) and the failing tests; the owner of the step implements; you review the diff. Both agents write tests first, as `.claude/rules/testing.md` ("Test plan before code") says.
- **Reviewer rule (owner, 2026-11-18):** as reviewer of an `agy` step you may delete the code `agy` generated for that step (its folder, tests and report) or send `agy` the exact changes to make, as you judge best. Rejected work is deleted, not patched silently. This covers only what `agy` produced, never the owner's or your own work.
- **Step report:** every step ends with `docs/steps/<step-id>.md`, filled from `docs/templates/step-report.template.md`: test plan, red evidence, endpoints table, C3 component diagram, checks run, files touched.
- Never edit `frontend/` yourself unless the owner asks. The frontend agent never edits `backend/` or a contract; the backend agent edits only the folder of its step and never a contract.
- The frontend agent has its own skills in `.agents/skills/`; Claude's are in `.claude/skills/`. A skill that exists in both (`pr`, `tdd`, `diagnosing-bugs`, `web-design-guidelines`) must say the same thing: change both together.
- If you change an API convention, update `GEMINI.md` and `.claude/rules/frontend.md` in the same change.

## Model roles (owner, 2026-11-18)

| Role | Model | Does |
|------|-------|------|
| Lead and dispatcher | this session (Sonnet 5.5) | reads the `todo` rows of `ROADMAP.md`, writes briefs, contracts and failing tests, picks who builds, reviews, commits |
| Implementers | Claude subagents `implementatore` (`model: sonnet`), several in parallel, each in its own git worktree and its own test database | build backend and frontend code of a step, tests first; preferred over `agy` for code (owner trusts them more) |
| ML and GenAI implementers | Claude subagent `implementatore` started with `model: opus` (Opus 5.5) | the parts that need ML or GenAI inside the web app: inference and engine adapters, quantization, evaluation and metrics, LoRA and training, GenAI sections (chat, generation streams, decision harness), kernels; same worktree and test database rules as the Sonnet implementers |
| Diagrams and endpoint docs | `agy --model gemini-4-hydrogen-high` | always writes sections 3 (endpoints table) and 4 (C3 diagram) of every step report, and the Mermaid diagrams in `docs/` |
| Frontend (`A-fe`) | `agy` with Gemini Hydrogen, as before | screens from the contracts |
| Final reviewer | Claude subagent `revisore` (`model: opus`) | at the end of every phase, and on every security-sensitive step (downloads, tokens, hashes, sandbox, sessions) before it is marked done |

- **Assignment preview (owner, 2026-11-18):** when the lead reads the `todo` rows of `ROADMAP.md`, it prints a table before starting anything: step, what it is, who builds it (Sonnet implementer, Opus 5.5 implementer, Claude Code lead, `agy`) and the reviewer. It then waits for the owner to confirm or change it. Default: steps marked `C` stay with the lead; ML and GenAI steps go to Opus 5.5; the rest of `A-be` to Sonnet; `A-fe` to `agy`. Does not apply to a step the owner already named in the same message.
- **Unclear spec:** an implementer that does not understand a section does not guess: it stops and returns its questions to the lead, who asks the owner (skill `grilling`, the owner calls it "grill-me") and then restarts it with the answers in the brief.
- **Parallel work:** only steps in different folders with no dependency; one worktree and one database (`core_test_<n>`, `TEST_CORE_DATABASE_URL`) per implementer, never the shared one.
- **Effort (owner, 2026-11-18):** low for mechanical turns (running a command already decided, formatting, tables); medium for implementers; high for planning, debugging and the Opus reviewer. For `agy`: `--model gemini-4-hydrogen-low` or `-medium` for diagrams and endpoint tables, `-high` for frontend code (`--effort` also works).
- **Context pruning:** Claude Code compacts the lead's context by itself, and a subagent starts fresh, so the levers we control are: one subagent per step, handoff through the brief and the step report, `/clear` between phases, and never feeding a subagent the lead's chat.
- **Tool output shaping:** read file ranges (Grep, then Read with `offset` and `limit`), pipe logs through `tail`, `head_limit` on searches, only failures from `test-runner`; the rules are in `.claude/agents/implementatore.md` and `revisore.md` ("Token discipline").
- **Tokens:** keep the prefix of every call stable (`CLAUDE.md`, rules, brief first; diff and logs last); hand work over through the brief and the step report, not through chat; skip checks whose git tree hash already passed; one subagent per step, not per small task.
- The loop stops and asks the owner when: a step touches an open decision (D3-D8); checks fail twice in a row; the context gets long (ask for `/clear`). It never pushes and never merges into `main`.

### Calling `agy` from here

`agy` (Antigravity CLI) is installed on this machine. To hand a frontend task to it, run from the repo root:

```bash
agy --mode accept-edits -p "<task: phase id, the contract path, what screen to build>"
```

- Always name the phase id and the contract file in the prompt; it reads `GEMINI.md` and `.agents/skills/`.
- Use `--mode plan` first when the screen is not obvious. Never pass `--dangerously-skip-permissions`.
- Review its diff and its report yourself. It must report the frontend checks it ran.
- Backend hand-off: a tiny trial step (2026-11-18) passed: tests first and committed alone, only its folder touched, checks run, report filled. Not yet run on a real step (pilot P1.7) or on a frontend phase.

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
uv run pytest                                   # tests (DB tests need TEST_CORE_DATABASE_URL)
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict app
uv run alembic -n core upgrade head             # Core DB migrations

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
