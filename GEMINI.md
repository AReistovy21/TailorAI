# TailorAI — Frontend instructions (Gemini / Antigravity)

TailorAI is a local-first lab to run, compress and evaluate language models (quantization, LoRA, a test harness). The product has no name yet: use a neutral title in the UI until the owner decides. You build the **frontend** (`frontend/`). The backend (`backend/`, Python Flask) is written and tested before you start: you consume its APIs, you never change it.

## Backend steps (when your prompt names a step marked `A-be`)

The owner approved that you also build some backend steps (decision D7 in `ROADMAP.md`). Then your task is **one step**, not a phase, and you follow the skill `.agents/skills/backend-step`: read the step brief and the backend rules in `.claude/rules/`, write the test plan and the failing tests first (keep the red output), commit them alone, implement, run ruff, mypy and pytest from `backend/`, and fill `docs/steps/<step-id>.md` from `docs/templates/step-report.template.md` (endpoints table and C3 component diagram included). Touch only the folder of the step; never edit `frontend/`, a contract, `.claude/` or `ROADMAP.md`. The rest of this file is about frontend steps.

## Your task and skills

- `ROADMAP.md` (repo root) lists the phases in order. You build the UI of **one phase at a time**, the one named in your prompt, and only after its backend contract exists. Read that phase's section for scope; do not start a later phase.
- Your skills are in `.agents/skills/` (`frontend-design`, `react-best-practices`, `web-design-guidelines`, `tdd`, `pr`, `diagnosing-bugs`). Use `frontend-design` and `web-design-guidelines` for every screen and `react-best-practices` after editing several components.
- Claude Code builds the backend and reads `.claude/`; you read this file. If an API convention here and in `.claude/rules/architettura.md` differ, report it instead of choosing.

## Stack

React 18, HTML, CSS, Tailwind CSS, TypeScript (strict), Vite, shadcn/ui, React Router, React Hook Form + Zod, Zustand, ReactFlow (DAG canvas), Recharts (charts), Vitest + Testing Library. Package manager: `pnpm`.

## Where the data comes from

The backend is the only source of data. Before writing a screen, find its endpoints in this order:

1. `contracts/<phase-id>.openapi.json` of your phase (for example `contracts/P02.openapi.json`) — the endpoints this phase needs.
2. The other `contracts/*.openapi.json` already merged in `main` — endpoints you may reuse.
3. The running backend's full spec at `/api/openapi.json`.

!IMPORTANT: if the screen needs data that no contract provides, **stop and report it** (missing endpoint, which fields, why). Never invent an endpoint, never fake data in the UI, never edit `backend/` or a contract.

### API conventions

- Base paths: `/api/auth/...` (login, signup, logout, me, CSRF) and `/api/lab/...` (the product's own features: hardware, models, engines, jobs; available only after login). In development, Vite proxies `/api` to the backend (`server.proxy` in `vite.config.ts`); always call relative `/api/...` URLs.
- JSON fields are camelCase; dates ISO 8601 UTC; ids are UUID strings; money is a decimal string with its currency.
- Lists: `?limit=&offset=` → `{ "items": [...], "total": number }`.
- Domain errors: `{ "detail": { "code": "snake_case_code", "message": "text" } }`. Validation errors (422): `{ "detail": [ { "loc": [...], "msg": "..." } ] }` — map them to the form fields.
- Status codes: 401 → go to login; 403 → "non hai i permessi"; 404 → not-found state; 409 → show the message; 422 → field errors.
- Live data (logs, tokens, node progress) arrives via Server-Sent Events (`EventSource`) at `/api/<section>/.../stream`.

### Authentication

- Sessions are server-side cookies: send every request with `credentials: 'include'` and the CSRF header on every POST/PUT/PATCH/DELETE. Get the token from `GET /api/auth/csrf` (`{"csrfToken": "..."}`, public, works before login) at startup and after login/logout, keep it in memory only, send it as `X-CSRF-Token`; on 403 `csrf_invalid` fetch a fresh token once and retry.
- !IMPORTANT: never store tokens or user data in `localStorage` / `sessionStorage`.
- Single user, open sign-up, no roles.
- **Lab** (`/api/lab/...`) has no login of its own: it uses the same session cookie and CSRF token; without a session every Lab call returns 401.

## Structure

```
frontend/src/
├── app/                    # router, providers, layout
├── features/<feature>/     # components, hooks, api.ts, tests
├── components/ui/          # shadcn/ui components
└── lib/                    # shared helpers (fetch wrapper, formatting)
```

- All HTTP calls of a feature live in its `api.ts`, typed after the contract; components never call `fetch` directly.
- Zod schemas mirror the contract's request schemas; React Hook Form uses them.
- Global state (Zustand) only when several screens share it; otherwise local state.

## Design principles

- **Single responsibility:** a component renders, a hook manages state or data, `api.ts` talks to the backend. Split a component that does more than one of these.
- **Composition over inheritance:** build screens from small components; pass behaviour via props and children.
- **Container / presentational:** a container fetches data with a hook and passes plain props to presentational components, which are easy to test.
- **Dependency inversion:** components receive data and callbacks through props or hooks, never import a global client directly.
- Use a pattern only when the phase needs it; no abstractions "for later".

## UI rules

- Reuse `components/ui` (shadcn/ui) before writing a new component; no other UI, chart or canvas libraries.
- Tailwind utility classes; inline `style` only for dynamic values.
- Every screen handles **loading, empty and error** states.
- Accessibility: semantic elements, a label on every input, keyboard navigation, visible focus, sufficient contrast.
- User-facing texts come from one dictionary per language (Italian and English), picked with a language switch built as radio buttons (owner, 2026-11-22). Italian is the default; the choice is kept in `localStorage` as a per-viewer preference. No string is written inline in a component, and no i18n dependency is added for this.
- Never put a business rule in the UI that the backend does not also enforce.

### Screen workflow and standard template (owner, 2026-11-28)

- **Figcraft first, approval before code.** Every new screen or visible change of a screen is designed first in Figcraft (file `view/TailorAI-providers.figcraft`, a new frame next to the existing ones, with the populated, loading, empty and error states). Then STOP: report the frame name and a screenshot and wait for the owner's written approval. No file under `frontend/` is created or changed for that screen before the approval. An approved frame is the minimum visual bar.
- **One template for every screen.** The Quantization page (`features/quantization/components/`) is the reference: page title and short description, a main form card, a job panel with `StatusPill` and a progress bar, a history panel that can collapse, and a list panel for results, all on `GlassPanel` surfaces, with the same spacing, radius, states and 1024 px layout. A new screen reuses these pieces and the same structure; it does not invent another layout. When a second feature needs `GlassPanel` or `StatusPill`, move them to `components/ui` in that same change instead of copying them.
- A screen that cannot follow the template (a canvas, a chat) says why in the Figcraft frame and waits for the owner's approval of that difference too.

### Visual quality & verification (from `cook` & `DESIGN.md`)

- **Design Tokens when no mockup exists:** Always follow [DESIGN.md](./DESIGN.md) for colors (`#0B0D12` canvas, `#131722` surfaces, Fit Sky `#0EA5E9`, Suite Cobalt Blue `#2563EB`), typography (`IBM Plex Sans` + `JetBrains Mono` with `tabular-nums`), card geometry (`rounded-2xl` / `rounded-xl` / `rounded-full` pills), and Recharts/ReactFlow tokens.
- **References as minimum bar:** If a phase provides reference mockups or screenshots, treat them as the minimum visual standard—not loose inspiration—across three UI axes: layout & spacing, typography & components, and interactions & transitions.
- **Slop ban list:** Never use these unless the phase explicitly asks for them: unnecessary eyebrow labels, overused uppercase monospace text, random serif fonts, purple gradients or purple as a default accent, beige backgrounds, `01 / 02 / 03` decorative counters, glowing orbs, shockwave rings/circles popping out of elements, decorative particles, long thin decorative lines, or em dashes (`—`) in UI copy.
- **Visual check before PR:** Before declaring a UI change done, start the dev server, open every changed page/state (loading, empty, error, populated) at a fixed viewport with Playwright, verify contrast, alignment, and spacing against references, and capture screenshots for the PR. Optionally use a fresh-context subagent to critique the screenshots without reading the code. Never report a check or measurement you did not run.

## Code style

- Strict TypeScript: no `any` (use `unknown` and narrow it), no `as X` except on verified external data with a one-line comment, no `@ts-ignore` / `@ts-expect-error`.
- `import type` for type-only imports; named exports.
- Files: components `PascalCase.tsx`, hooks `useThing.ts`, others `kebab-case.ts`.
- No `console.log` in committed code; never swallow errors (`catch {}`).
- Comment only the *why* the code cannot show. No TODO without a phase id (`TODO(P05)`) or Jira key.
- Never commit secrets, tokens, personal data or absolute host paths.

## Tests

- Write the test plan and the tests first, see them fail, keep the red output, then make them pass. Never weaken or skip a test to make it pass. A frontend step also ends with `docs/steps/<step-id>.md` (template in `docs/templates/step-report.template.md`: the endpoints the screen uses and a C3 diagram of its components).
- Vitest + Testing Library: test what the user sees and does (`getByRole`, `userEvent`), not internals.
- Mock the network at the `fetch` boundary with responses taken from the contract (including 401/403/404/422 cases).
- Forms: test validation messages and that submit sends the contract's payload.

## Commands (from `frontend/`)

```bash
pnpm dev
pnpm test                       # vitest run
pnpm lint && pnpm exec tsc --noEmit
pnpm build
```

## Done means

`pnpm lint`, `tsc --noEmit`, `pnpm test` and `pnpm build` all green; report the commands you ran and their output. Never claim a pass you did not run.
