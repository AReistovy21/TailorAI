---
paths:
  - "**/*.py"
  - "**/*.ts"
  - "**/*.tsx"
---

# Code Style Rules

## Python

- Type hints on every function, method and module-level constant. `mypy --strict` must pass.
- Never use `Any`. Use `object` at external boundaries and narrow it; no `# type: ignore` without a one-line reason.
- `ruff check` and `ruff format` must pass. No unused imports or variables.
- Use `async def` for routes and services that touch the database, Redis or the network.
- Naming: modules and functions `snake_case`, classes `PascalCase`, constants `SCREAMING_SNAKE_CASE`, booleans `is_` / `has_` / `can_`.
- Public functions and classes have a short docstring saying what, not how.
- Use the `logging` module through `app/core/logging` — never `print`.

## TypeScript / React

- `strict` mode. Never use `any`; use `unknown` at boundaries and narrow it.
- No `as X` assertions except on verified external data (one-line comment why). No `// @ts-ignore` or `// @ts-expect-error`.
- `import type` for type-only imports. Named exports, no default exports (except where a tool requires one).
- Components `PascalCase.tsx`, hooks `useThing.ts`, other files `kebab-case.ts`.
- ESLint and `tsc --noEmit` must pass.
- No `console.log` left in committed code.

## Errors

- Never swallow an exception: no empty `except:` / `catch {}`, no bare `except Exception: pass`.
- Catch only what you can handle; re-raise or wrap the rest with context.
- Error messages shown to users never contain stack traces, SQL or secrets.

## Comments

- Comment the **why** that the code cannot show, in one line. No comments that repeat the code.
- No TODOs without a phase id or Jira key (`# TODO(P05): ...`, `# TODO(TAILOR-123): ...`).
