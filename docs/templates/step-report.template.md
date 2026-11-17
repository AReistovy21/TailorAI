# Step report: P<phase>.<n> <short name>

Copy this file to `docs/steps/P<phase>.<n>.md` and fill every section. Delete nothing; write "none" when a section does not apply. Never report a check you did not run.

- **Step:** P<phase>.<n>
- **Owner:** Claude Code | agy backend | agy frontend
- **Branch / commits:** `feat/<phase-id>-<slug>`, test commit `<hash>`, implementation commit `<hash>`
- **Date:**

## 1. What the step does

Two or three sentences, in plain words.

## 2. Test plan (written before the code)

| # | Kind | Test name | What it proves |
|---|------|-----------|----------------|
| 1 | pure function / endpoint / contract / adapter / job stream / UI | `test_<function>_given_<condition>_<outcome>` | |

Kinds and the minimum for each are in `.claude/rules/testing.md` ("Test plan before code").

**Red evidence:** paste the failing run (command and the lines that show the tests fail for the right reason) taken **before** any implementation.

## 3. Endpoints created or changed

Leave the table empty with "none" if the step has no HTTP endpoint.

| Method | Path | Auth | Request body / query | Response (status: schema) | Error codes | Contract file |
|--------|------|------|----------------------|---------------------------|-------------|---------------|
| GET | `/api/lab/...` | session + CSRF | none | `200: XRead` | `401`, `404 not_found` | `contracts/P01.<n>.openapi.json` |

Streams (SSE): path, event names, example payload.

## 4. Component diagram (C3)

Draw only the components this step adds or touches, inside their container (core or plugin) and the neighbours they talk to. Mermaid, one diagram:

```mermaid
C4Component
  title P<phase>.<n> <name>, components

  Container_Boundary(lab, "Backend: lab") {
    Component(router, "Router", "Flask blueprint", "Parses the request, calls the service")
    Component(service, "Service", "Python", "Business rules")
    Component(adapter, "Adapter", "Protocol", "Talks to one external system")
  }
  System_Ext(ext, "External system", "Hugging Face, nvidia-smi, llama.cpp")
  ContainerDb(db, "Database", "PostgreSQL", "Core DB or Lab DB")

  Rel(router, service, "calls")
  Rel(service, adapter, "uses")
  Rel(adapter, ext, "calls")
  Rel(service, db, "reads/writes")
```

Under the diagram, one line per component: file path and responsibility.

## 5. Checks run

| Command | Result |
|---------|--------|
| `uv run ruff check . && uv run ruff format --check .` | |
| `uv run mypy --strict app` | |
| `uv run pytest` | |
| `pnpm lint && pnpm exec tsc --noEmit && pnpm test && pnpm build` (frontend steps) | |

## 6. Files touched

List every file. A step may touch only the folder named in its brief; anything outside it must be explained here or the step is rejected.

## 7. Open points

Anything skipped, not verified, or that the next step must know.
