# Architecture Rules

Always loaded. `ROADMAP.md` is the source of truth for what to build and in which order (it replaces the Jira C4 model for the new scope): if a request conflicts with it, stop and ask.

## Stack

- **Backend:** Python 3.12+, Flask, Pydantic v2, SQLAlchemy 2.0 (async, `asyncpg`), Alembic, Redis; DuckDB (from P3, evaluation results over Parquet files).
- **Frontend:** React 18, HTML, CSS, Tailwind CSS, TypeScript (strict), Vite, shadcn/ui, React Router, React Hook Form + Zod, Zustand, ReactFlow, Recharts.
- **Contracts:** OpenAPI 3 in JSON, one file per work item: `contracts/<phase-id>.openapi.json` (a roadmap phase such as `P02`; older files keep their Jira key `<KEY>`).
- **Model tooling:** llama.cpp (convert, quantize, imatrix, inference) is run as a subprocess behind an adapter. Inference engines are pluggable (decision D2): llama.cpp is one adapter, the user can add others (vLLM, AWQ/GPTQ, custom). **PyTorch** is optional: the P1 bandwidth benchmark uses it only if already installed (profiler daemon, with a table fallback); it becomes required only for training (P6) and kernel reference implementations. Other libraries (LoRA training) are chosen in the phase that needs them, not before.
- **GPU kernels:** when a phase needs it (for example custom quantization, dequantization or KV cache kernels), the code may be written with the Python library **Triton**, or directly as **CUDA** kernels. Not before a phase asks for it; each kernel sits behind an adapter and has a reference implementation in plain PyTorch/NumPy to test it against.

## Sections and databases

The code is split into **sections**. !IMPORTANT: there is NEVER one shared database.

| Section | Database | Notes |
|---------|----------|-------|
| Tailor-Fit (`fit`) | Fit Database (PostgreSQL) | Fit auth stays. Hugging Face connector, llama.cpp adapter and GPU catalog are kept. |
| Suite (`suite`) | Suite Database (PostgreSQL) | Users, roles, permissions, and the job runner with SSE. Stays. |
| Lab (`lab`) | Lab Database (PostgreSQL) | New product features, `backend/app/lab/<feature>/`, Alembic env `migrations/lab` (decision D1). Created with the first table (P2 or P3). Holds metadata only: path, size and SHA-256 of files. |
| Evaluation results | Parquet files + DuckDB | From P3. Parquet files in the data directory; DuckDB is an embedded query engine over them (`read_parquet`), not a server and not a second source of truth for metadata. |
| Sessions / auth | Redis | Mandatory for sessions and auth rate limits. |

- New product features go in `lab` (D1). Ask before adding a table that is not in the current phase.
- A new section gets its own database only when the roadmap asks for it.
- Code of one section NEVER opens the other section's database. Cross-section data goes through that section's API or the auth bridge below.

## Authentication

- **Fit:** single user per account, open sign-up (no admin approval), NO roles, NO RBAC.
- **Suite:** RBAC. Permissions live in the Suite DB as `<resource>:<action>` strings (e.g. `users:manage`); roles are customizable sets of permissions.
- **Both:** server-side session cookies stored in Redis, CSRF protection, Argon2 password hashing, brute-force limits. Never put sessions in JWTs stored in `localStorage`.
- **Bridge Suite → Fit:** a short-lived, signed, one-time token. No new sign-up, no roles copied into Fit.
- **Bridge Fit → Suite:** only a Suite admin with `users:manage` invites the Fit user by email, with a required role. Fit itself never sends invites.

## Directory layout

```
backend/
├── pyproject.toml
├── app/
│   ├── main.py                 # app factory, mounts the routers
│   ├── core/                   # settings, logging, errors, security, redis
│   ├── db/
│   │   ├── fit.py              # engine + session dependency for the Fit DB
│   │   ├── lab.py              # same for the Lab DB (with the first Lab table)
│   │   └── suite.py            # engine + session dependency for the Suite DB
│   ├── fit/<feature>/          # Tailor-Fit features
│   │   ├── models.py           # SQLAlchemy models (Fit Base)
│   │   ├── schemas.py          # Pydantic request/response schemas
│   │   ├── service.py          # business logic
│   │   ├── router.py           # Flask blueprint routes
│   │   └── tests/
│   ├── lab/<feature>/          # new product features, same shape (Lab Base when it has tables)
│   └── suite/<feature>/        # same shape, Suite Base
├── migrations/
│   ├── fit/                    # Alembic environment of the Fit DB
│   ├── lab/                    # Alembic environment of the Lab DB
│   └── suite/                  # Alembic environment of the Suite DB
└── tests/e2e/
frontend/
└── src/
    ├── app/                    # router, providers, layout
    ├── features/<feature>/     # components, hooks, api.ts, tests
    ├── components/ui/          # shadcn/ui components
    └── lib/                    # shared helpers
contracts/
└── <phase-id>.openapi.json
```

## Layering

- **Router:** parses the request with a schema, calls the service, returns a response schema. Nothing else.
- **Service:** the only place with business logic and database access.
- **Models:** database shape only. **Schemas:** API shape only. Never return an ORM object from a route.
- `app/core` never imports from `app/fit` or `app/suite`.
- A feature may use another feature of the **same section** only through its service.
- !IMPORTANT: no circular imports between features.

## Architectural style

- **Modular monolith per section**: one Flask app; each section (`fit`, `suite`) is a set of independent feature modules with its own database. A feature can be extracted into its own service later without rewriting it, because it talks to others only through services or APIs.
- **Layered inside each feature**: router (HTTP) → service (business rules) → models (storage). Dependencies point inward only: the service knows nothing about HTTP, the models nothing about the service.
- **External systems behind adapters**: inference engines, quantization tools, the Hugging Face Hub, email are wrapped in a small client module in `app/core` or the feature. The service depends on that client, never on the raw library or binary, so tests can swap it.

## Design principles (SOLID, applied pragmatically)

- **S — Single responsibility:** one module = one reason to change. A router does HTTP, a service does rules, a client talks to one external system. If a function needs "and" to describe it, split it.
- **O — Open/closed:** add new variants by adding code, not by editing a growing `if/elif` chain (e.g. a new quantization method or inference engine = a new adapter registered in one place).
- **L — Liskov substitution:** every implementation of a `Protocol` must be usable wherever the protocol is expected, with the same return types and errors (real client and test fake behave alike).
- **I — Interface segregation:** small `typing.Protocol`s with only the methods the caller uses; no "god" interfaces.
- **D — Dependency inversion:** services receive their dependencies (session, clients, settings) as parameters from the route/app factory; they never build them or read globals.

## Design patterns: when to use them

Use a pattern only when it solves a problem the phase actually has; never "for later".

| Pattern | Use it for | In TailorAI |
|---------|------------|-------------|
| Dependency Injection | Passing sessions, clients, current user | Explicit parameter injection / Flask app extensions |
| Adapter | Wrapping an external API, binary or library | llama.cpp, vLLM, Hugging Face Hub, email |
| Strategy | Interchangeable algorithms chosen at runtime | quantization methods (GGUF, AWQ, GPTQ, FP8), engines, model swap |
| Factory | Building objects with many valid configurations | test data factories, adapter selection |
| Unit of Work | Several writes that must succeed together | one transaction per service call |
| Observer / events | Notifying without coupling (SSE streams) | live logs, node progress |

Anti-patterns: singletons holding state, service locators, deep inheritance trees (prefer composition), generic `BaseService`/`BaseRepository` classes nobody needs yet.

## APIs for the frontend

The backend is the only source of data for the frontend; the frontend agent (see `GEMINI.md`) builds the UI from what the backend exposes.

- Every endpoint the UI needs is described in `contracts/<phase-id>.openapi.json`, and the running app serves the full spec at `/api/openapi.json`.
- If the contract of the phase exists, the routes MUST match it (paths, methods, status codes, schemas). If the code needs a different contract, update the JSON file in the same change and say why in the PR.
- Base paths: `/api/fit/...`, `/api/suite/...` and `/api/lab/...`; auth endpoints under `/api/fit/auth/...` and `/api/suite/auth/...`. Lab has no login: its routes use `@require_fit_login` (Fit session) and the Fit CSRF check, which covers `/api/fit/` and `/api/lab/`.
- One error shape for domain errors: `{"detail": {"code": "<snake_case_code>", "message": "<human text>"}}`. Validation errors (422) use the standard Pydantic shape `{"detail": [{"loc": [...], "msg": "..."}]}`.
- Lists that can grow take `?limit=&offset=` and return `{"items": [...], "total": <int>}`.
- JSON field names in camelCase in the contract and the API (Pydantic alias generator); Python code stays snake_case.
- Dates in ISO 8601 UTC; ids as UUID strings; money as decimal strings with the currency.
- Streams (live logs, tokens) use Server-Sent Events under `/api/<section>/.../stream`.
- A backend phase is done only when its endpoints are in the contract, return the documented shapes and are covered by tests: the frontend agent starts after that.

## Local-first and long jobs

- The product runs on machines the user owns: the local one, and remote ones connected in the Machines section (P11, decision D6). No call to a paid or remote service unless the roadmap phase asks for it.
- Jobs, hardware reads and engines take a `machine_id` (default: local), so the same code can run on a remote machine through its agent. Never hardcode "this machine" in a service.
- Anything slow (download, conversion, quantization, evaluation, training) is a **job**: started by a POST that returns a job id, with progress and logs streamed over SSE (reuse `app/suite/jobs`). A request never blocks on it.
- Run external tools (llama.cpp binaries, converters) as subprocesses with an argument list, never a shell string; capture their output into the job log; allow cancel.
- Large files (models, quantized artifacts, reference logits) live on disk under a configured data directory, never in a database; the database stores their path, size and SHA-256.
- Model-written code is never executed outside the sandbox chosen in D3.
- A compression or fine-tuning result is only reported with its evaluation (ROADMAP P3): never claim a quality without a measurement.

## General programming rules

- Do only what the phase asks. No speculative options, flags or abstractions "for later".
- Reuse what exists before writing something new; no new dependency for a few lines of code.
- Small functions with one job; early returns over nested `if`.
- Validate every input at the boundary (request schemas, Zod forms, external APIs).
- Never log or commit secrets, tokens, personal data or absolute host paths. Config comes from environment variables via settings.
- Delete dead code instead of commenting it out.
