# Roadmap

Source of truth for **what to build and in which order**. It replaces the Jira backlog and the old C4 model for the new scope: do not create Jira tickets for these phases. The raw idea notes are in `scope.md`; this file is the ordered, actionable version.

If a request conflicts with this file, stop and ask. When a phase or step changes, edit this file in the same change.

## Product

A local-first lab to run, compress and evaluate language models on the user's own machine. The product has no name yet (D5 proposes TailorAI).

- Everything runs on **machines the user owns**: this one, or remote ones they connect (section **Machines**). The only paid service is GPU the user rents from a cloud provider they connect with their own key (D9); no price scraping.
- **Machines:** a section that lists the devices, local and remote. On a connected remote machine the user can do every operation the web app offers (download, quantize, evaluate, fine-tune, run the harness) on that machine's resources.
- **Quantization** tailored to the user's domain, measured against the original model.
- **LoRA / QLoRA** as an optional tool the user can use when needed (domain adaptation, recovery after compression), not as the core.
- A **harness**: a mini software factory where the user's own setup (orchestrator + quantized agents) is tested and qualified.
- **KV cache transfer** between models, first within one family.

## How the work is split

Every phase is cut into **steps** `P<phase>.<n>` (for example `P1.4`). A step is the unit of work: one folder, one owner, one commit (or a few), one set of tests, one contract.

### Agents

| Agent | Role | Builds | Reads |
|-------|------|--------|-------|
| Claude Code | **Lead.** Writes the contract and the failing tests of each step, builds the core abstractions and every security-sensitive step, reviews what the others produce. | `backend/` (steps marked `C`), contracts, tests | `.claude/CLAUDE.md`, `.claude/rules/` |
| Claude subagents `implementatore` (Sonnet) and `revisore` (Opus) | **Decided 2026-11-18.** Sonnet implementers build `A-be` steps by default, in parallel worktrees; Opus reviews every security-sensitive step and the end of each phase. Gemini Hydrogen (`agy`) writes the endpoint tables and C3 diagrams of every step report. | `backend/`, `frontend/`, `docs/steps/` | `.claude/CLAUDE.md` (Model roles) |
| Gemini / Antigravity (`agy`), backend worker | **Approved (D7).** Implements a step whose contract and failing tests already exist, until the tests pass. Gemini Neon can also be used here, next to the Claude implementers (owner, 2026-11-24). | `backend/` (steps marked `A-be`), only inside the folder named in the step brief | `GEMINI.md`, `.agents/skills/` (skill `backend-step`) |
| Gemini / Antigravity (`agy`), frontend | Builds the screens of a phase from its contracts. | `frontend/` only (steps marked `A-fe`) | `GEMINI.md`, `.agents/skills/` |
| `esploratore`, `test-runner` (Claude subagents in `.claude/agents/`) | Read-only search; running ruff, mypy, pytest and reporting only the failures. | nothing | the repo |

**Owner mark in the step tables:** `C` Claude, `A-be` agy backend, `A-fe` agy frontend, `AM` the owner writes it; an Opus implementer only helps when the owner asks (used for the GPU kernels, written in Triton: P1.28, P3.1b, P5.2b, P5.3b).

### Step handoff

1. Claude writes the **step brief**: goal, the one folder the step may touch, the `Protocol` or the contract, the failing tests (hand-computed cases for pure functions), the checks to run.
2. Contract first when the step has HTTP endpoints: `contracts/P<phase>.<n>.openapi.json` (two-digit phase for older files, such as `P01.openapi.json` for P1.1). Steps without endpoints have the `Protocol` and the tests as their contract.
3. The owner implements until ruff, mypy and pytest are green and reports the checks it ran.
4. Claude reviews the diff against the brief and the rules. A step that touches files outside its folder is rejected. As reviewer, Claude may delete the code `agy` generated for the step or instruct `agy` on what to change (owner rule, 2026-11-18).
5. Steps in different folders with no dependency between them can be built in parallel (separate git worktrees); steps in the same folder go one after the other.
6. The frontend part of a phase starts only when the contracts of its backend steps are done and tested. The contract is the only handoff between backend and frontend.

### Tests and report first

- Both agents write the **test plan and the failing tests before any implementation** (`.claude/rules/testing.md`, "Test plan before code"); tests are committed first, the implementation second.
- Every step ends with `docs/steps/P<phase>.<n>.md`, filled from `docs/templates/step-report.template.md`: test plan, red evidence, endpoints created, C3 component diagram, checks run, files touched. `agy` fills it for its own steps; Claude fills it for the others.

### Using `agy` for the backend: approved (D7, 2026-11-18)

Backend work is large, so `agy` takes the steps that are easy to specify and check: pure functions, parsers, plain adapters with a ready `Protocol` and ready tests. Claude keeps the abstractions (`Protocol`s, registries), anything with security or integrity (downloads, tokens, sandbox, remote agent), auth and databases. The rules changed accordingly in `.claude/CLAUDE.md`, `GEMINI.md` and `.claude/rules/testing.md`, and `.agents/skills/backend-step` tells `agy` how to work. Start with a **pilot on P1.7** (pure fit estimate); extend to other `A-be` steps only if the pilot passes review without rework. The `agy` hand-off has not been run end to end yet: check it on the pilot.

## Status legend

`todo` · `doing` · `done`. Update the tables when a phase or a step changes state.

| Id | Phase | UI | Depends on | Status |
|----|-------|----|-----------|--------|
| P0 | Foundations and cleanup | no | none | done |
| P1 | Local setup | yes | P0 | done |
| P1b | Auth rework: password policy, email code, Google and GitHub sign-in | yes | P1 | done (P1b.1 to P1b.4 merged; the review and the live Google/GitHub test were done by the owner) |
| P1c | UI redo (Figma designs by the owner) | yes | P1b | doing (first pass done and merged; placeholders and backend gaps listed in the phase) |
| P2 | Post-training quantization | yes | P1 | todo |
| P3 | Evaluation | yes | P2 | todo |
| P4 | Degradation analysis | yes | P3 | todo |
| P5 | Domain-aware compression | yes | P3 | todo |
| P6 | LoRA / QLoRA tool | yes | P3, P5 | todo |
| P7 | Constrained decoding and verification | partly | P3 | todo |
| P8 | Harness (mini software factory) | yes | P5, P6, P7 | todo |
| P9 | Fit to this machine | partly | P1, P3 | dropped (owner, 2026-12-04) |
| P10 | KV cache transfer | partly | P2, P3 | todo |
| P11 | Machines: remote devices | yes | P1, P2 | todo (P11.8 cloud GPU providers first, before P2: owner, 2026-11-23) |

Not scheduled (research): non-uniform quantization (AQLM, QuIP#), KV transfer across model families.

### Scope until 2026-12-13 (owner, 2026-12-04)

The deadline is 13 December 2026, so each phase is cut to a slice that works end to end. Everything outside the slice stays in the tables below as "later".

| Phase | In the slice | Left for later |
|-------|--------------|----------------|
| P3 | P3.8 as one vertical slice (contract, a job that runs an evaluation, one screen to see the results and compare two artifacts); `revisore` on P3; issues 76 to 78; merge of P3.5b-3a and P3.5b-4 | P3.1b, BFCL, RULER, HumanEval, P3.5b-3b, issues 74 and 75 |
| P5 | P5.1 calibration sets and imatrix, P5.2 layer contribution (no kernel), P5.3 mixed precision per tensor, the UI of these | P5.2b, P5.3b, P5.4, P5.4b (QDA loop, with the Suite) |
| P6 | P6.1 hardware gate (D4; without the offer of a remote machine until P11.2), P6.2 dataset import, P6.3 training as a job, P6.5 evaluation, the UI of these | P6.4b multi-LoRA; P6.4 merge and export only if time is left |
| P7 | P7.1 constrained decoding, P7.2 verification gates with the D3 sandbox | P7.3 entropy, P7.4 UI |
| P8 | P8.1 D3 sandbox, P8.2 integration of an open-source harness (not chosen yet), P8.5 score of a configuration, P8.6 n8n-style node graph | P8.3 and P8.4 (dropped) |
| P9 | dropped | everything |
| P10 | the owner looks at it | everything |
| P11 | the cloud providers already merged | P11.1 to P11.7 (the remote agent), P11.8h to P11.8j |


## Open decisions

Resolve these before the phase that needs them.

| Id | Decision | Needed by |
|----|----------|-----------|
| D1 | **Decided (2026-11-17):** new features live in a new section `lab` (`backend/app/lab/<feature>/`) with its own PostgreSQL database (Lab DB, Alembic env `migrations/lab`). `fit` and `suite` keep their databases. | P1 |
| D2 | **Revised and extended (2026-11-17):** no minimum OS or GPU and no fixed engine set. Inference engines and quantizers/exporters are fully pluggable through `Protocol` + registry, with zero lock-in on llama.cpp. Built-in adapters (llama.cpp, vLLM, Transformers, OpenAI-compatible endpoints) coexist with user-loaded binaries or scripts validated through a JSON capability manifest. The fit estimate says what the machine can run. | P1 |
| D3 | **Decided (owner, 2026-12-04):** code written by a model runs only in an ephemeral rootless container (Docker or Podman) with `--network none`, a read-only root filesystem (writable `/tmp` in RAM), CPU and RAM limits and a strict timeout. Without a container runtime the dangerous steps do not start: no weaker fallback (a restricted subprocess cannot cut the network on Windows). The harness itself runs on the machine in use (this one, or the remote one when the job targets it), outside the container, because it must reach the model's endpoint; only the commands and tests it wants to run go into the container, with the work folder mounted. The harness is part of the setup of a machine, with the models and the inference engine. | P8 |
| D4 | **Decided (owner, 2026-12-04):** QLoRA (4-bit NF4, gradient checkpointing, `paged_adamw_8bit`) needs at least 6 GB free VRAM (NVIDIA compute capability 7.5 or higher, or Apple Silicon with 16 GB unified memory or more); 16-bit LoRA needs 12 GB free VRAM. Below 6 GB, local training is blocked in the UI with a prompt to pick a connected remote machine (P11). | P6 |
| D5 | **Proposed:** TailorAI, keeping the existing `TAILOR-*` contract prefixes and the idea of tailoring models to local hardware and user domains. | P1 (UI copy) |
| D6 | **Proposed:** a lightweight Python agent on the remote device connects outbound to the main Lab server over a TLS WebSocket or gRPC channel, authenticated by a per-node token or mTLS (no inbound firewall or NAT setup). Heavy artifacts (weights, Parquet) move by chunked HTTP/2 with mandatory SHA-256 verification. `HF_TOKEN` stays in volatile memory on the remote and only when the user explicitly allows it. | P11 |
| D8 | How later sections attach to the core: **microkernel** (plugins loaded in the same process, a `Protocol` + registry, as D2 already does for engines) or **microservices** (separate processes talking over HTTP, as D6 does for remote machines). Open; leaning microkernel first, with plugin boundaries clean enough to extract one later. | P2 |
| D9 | **Decided (owner, 2026-11-23):** besides machines the user owns (D6), the Machines section can connect GPU rented from cloud providers: RunPod, Vast.ai and Modal, each behind a `MachineProvider` `Protocol` + registry like D2. The user's own API key is stored encrypted at rest (same scheme as P1c.8a) and never returned. This is the only place where the app calls a paid service, and only after the user connects a provider. Starting an instance costs the user money: the UI says so before the call. | P11.8 |
| D10 | **Decided (owner, 2026-12-04):** besides models on machines the user owns, an LLM can be reached through an API with the user's own key (a subscription, or a router with an OpenAI-compatible endpoint). For now only as the judge of P3.5b-4; the choice of the agent or orchestrator model belongs to the Suite section (P5.4b). Rules: HTTPS only, no address on this machine or on a private network; the key is stored encrypted like the cloud provider keys (D9), never returned or logged; before each run the user is told that the task text and the answers leave the machine and that the calls cost money (number of calls and a token estimate, never a price: the provider knows it); there are no weights to hash, so the model id and the version the API declares are recorded in `config_hash`; such a judge is not reproducible bit for bit (the provider may change the model), and the report says so. | P3.5b-4 |
| D7 | **Decided (2026-11-18):** `agy` builds the backend steps marked `A-be`, tests first, with a pilot on P1.7. | P1.7 |

## Architecture direction (decided 2026-11-18)

- **Suite is gone.** There are no roles, permissions, groups, invitations, API keys or admin screens. Its endpoints are re-homed in the sections of the web app (below), not kept under `/api/suite`.
- **The product starts from a core:** (1) login, signup and auth; (2) the **Setup** view with the model catalog; (3) the **Machines** view. Nothing else exists until these work.
- **Every later section (quantization, evaluation, LoRA, harness, KV cache, remote machines) is a plugin of the core,** either in-process (microkernel) or a separate service (microservice). Which one is open decision D8, taken before P2. Patterns, contracts and owners for those sections are **not** designed now: each section is detailed when its phase starts.
- **Where the code lives:** auth, sessions, CSRF and the job runner (with SSE) are in `backend/app/core/`; everything else is in `backend/app/lab/<feature>/`. `app/suite` and `app/fit` disappear (their useful parts, `hf_connector`, `local_llm` and the GPU catalog, move into `lab`).
- **Databases:** **Core DB** (the old Suite database, renamed: users and jobs) and **Lab DB** (from P2, artifacts). Still no database shared between the two.
- **API paths:** `/api/auth/...` (login, signup, logout, me, CSRF) and `/api/lab/...` (catalog, machines, engines, jobs). Frontend routes: `/login`, `/signup`, `/setup`, `/machines`. These replace `/api/suite/...`, `/api/fit/...` and `/fit/*`.
- `.claude/CLAUDE.md`, `.claude/rules/` and `GEMINI.md` still describe `suite`/`fit`: step P1.0 updates them in the same change.

## Phases

Each phase lists its steps and what "done" means. A phase ends only with ruff, mypy, pytest (and the frontend checks when it has UI) green.

### P0 Foundations and cleanup (done)

- Rewrite `CLAUDE.md`, `.claude/rules/`, `GEMINI.md`, this file.
- Decide D1 to D5 with the owner.
- **Keep:** auth (Suite and Fit login, signup, sessions, CSRF), `suite/jobs` with the SSE stream, `fit/hf_connector`, `fit/local_llm` (llama.cpp adapter), `fit/recommend/gpu_catalog` (GPU specs).
- **Removed (owner approved 2026-11-17), PRs #24 and #25 closed:** recommend-preview endpoint, VRAM math and `FitPipelineConfig`, DuckDB snapshot store, `FIT_CLOUD_*` and the other `fit_config.json` parameters, contracts TAILOR-80 and TAILOR-81. The VRAM math comes back in P1 in a different form.
- Done: docs consistent, decisions recorded here, legacy removed, backend and frontend checks green.

### P1 Local setup

Two data groups decide whether a model is worth downloading: (1) the **machine components** (GPU, VRAM, RAM, disk, OS: `nvidia-smi`, system info), local only; (2) the **model requirements** read from Hugging Face. The user first picks a **family** to search: LLM, BERT, embedding model, or a Model Decision Language (MDL): non-autoregressive "System 1" models that return a choice, score or probability instead of text (Laya, `convaiinnovations/laya`, ModernBERT-large, Apache 2.0, local; Jev is closed and commercial, so it cannot run locally). Only that family's models are fetched. Inference engines are pluggable (D2); the compatibility rule below applies to every option shown.

| Step | What | Pattern | Contract | Owner | Needs | Status |
|------|------|---------|----------|-------|-------|--------|
| P1.0 | **Remove Suite and re-home auth and jobs.** Delete `app/suite`, `migrations/suite`, `contracts/suite-users`, the Suite settings and the Suite-to-Fit bridge. Move login, signup, sessions, CSRF and the `LoginStore` of Fit into `app/core/`; `FitUser` and the job table go to the Core DB (`app/db/core.py`, `migrations/core`, `CORE_DATABASE_URL`); move `hf_connector`, `local_llm` and the GPU catalog into `app/lab/`; delete the dead remains of `fit` (`cloud_prices`, `recommend`, `snapshot_sync`) after checking they are unused; endpoints become `/api/auth/...` and `/api/lab/jobs/...`; update `CLAUDE.md`, the rules, `GEMINI.md`, contracts and tests | Dependency Injection | `auth` and `jobs` contracts rewritten (`P01.0`) | C | P0 | done |
| P1.0f | **Frontend cleanup:** delete the Suite screens (Suite login, users, job dashboard of Suite, `SuiteProvider`, `suite-http`), keep one login and signup, new routes `/login`, `/signup`, `/setup`, `/machines`, jobs stream path `/api/lab/jobs/.../stream` | | uses `P01.0` | A-fe | P1.0 | done |
| P1.1 | Hardware inventory endpoint; profiler daemon with the bandwidth fallback chain (see below); Fit login guard on `/api/lab`; dev script starts server and profiler | Strategy (bandwidth sources), Adapter (`nvidia-smi`) | `P01.openapi.json` | C | P0 | done |
| P1.2 | **Machines, local part:** the Machines section lists devices; in P1 one entry, this machine. Every job and hardware read takes a `machine_id` (default local) | Dependency Injection (`MachineTarget`) | `P01.2` list machines | C | P1.1 | done |
| P1.3 | **Lab jobs:** long operations (downloads, installs) as jobs with live logs over SSE, carrying `machine_id`; the runner already lives in `app/core/jobs` after P1.0 | Observer, Unit of Work | `P01.3` start job, stream | C | P1.0, P1.2 | done |
| P1.4 | **HF catalog by family:** browse and filter, one family at a time (LLM, BERT, embedding, MDL); gated models with `HF_TOKEN`. Reuse `fit/hf_connector` | Adapter (`HubClient`), Strategy (one per family: search filter and metadata parser) | `P01.4` | A-be | P0 | done |
| P1.5 | **Model requirements** from Hugging Face: real file sizes, `config.json` (layers, kv heads, `head_dim` if present), MoE total and active parameters | Adapter, pure parser | `P01.5` | A-be | P1.4 | done |
| P1.6 | **Model download** as a job, gated models, SHA-256 check | Adapter, Observer | `P01.6` | C | P1.3, P1.5 | done |
| P1.7 | **Fit estimate** (pure functions, tests on hand-computed cases): weights from real file size (parameters times bits only when unquantized; MoE uses total parameters for memory and active ones for speed), KV cache from `config.json`, context 4096 and 16-bit KV by default (the user can change the context), free VRAM of the local GPU, RAM and disk checks, hybrid offload, tokens/s only (no TFLOPS). Verdict: all on GPU, hybrid, too big, or unknown when data is missing. Always labelled "estimated"; the measured tokens/s is shown next to it after the first run. Computed on the fly, nothing stored | Pure functions; Strategy for weight size (real file / unquantized) and dense / MoE | `P01.7` | A-be (pilot) | P1.1, P1.5 | done |
| P1.8 | **First-start filter:** the setup shows only the models the machine can run, judged from each model's requirements; one family at a time, starting with the ones the user picks | Composition of P1.4 and P1.7 | `P01.8` | A-be | P1.4, P1.7 | done |
| P1.9 | **Engine contract and registry:** `InferenceEngine` `Protocol`; the orchestrator never imports an inference library directly; each engine declares its memory overhead (default 1 GB) and, per version, weight formats, KV cache types, minimum GPU architecture per format, token probabilities returned, tool-call support | Strategy + Registry | `P01.9` list engines | C | P1.2 | done |
| P1.10 | **Capability snapshots:** every detection stored as a snapshot with date and hash in a JSON file in the data directory (no database table in P1; the Lab database arrives with the first artifact table in P2); a malformed declaration is rejected and the last valid snapshot stays (TAILOR-170) | Immutable value object, validation at the boundary | internal (`Protocol` + tests) | A-be | P1.9 | done |
| P1.11 | **Engine manager:** download from trusted sources (SHA-256 checked) or load from the user's disk; custom engine: a binary or script with `engine_manifest.json` (supported formats, declared VRAM overhead, top-128 logprobs, grammar and tool-call support), validated and stored in the snapshot | Factory (adapter from a manifest), Adapter | `P01.11` | C | P1.3, P1.10 | done |
| P1.12 | **Compatibility rule** (extends TAILOR-172 to the whole pipeline, used in P1, P2 and P6): enabled options = engine capability snapshot ∩ target hardware architecture ∩ model source format. With vLLM only AWQ, GPTQ or FP8 recipes and exports; with llama.cpp the GGUF formats (Q4_K_M, Q5_K_S, Q8_0) and CPU/GPU hybrid offload; with a custom engine its manifest drives the VRAM fit and the allowed formats. A blocked option always shows the reason | Pure function | `blockedReason` field in P1.4, P1.7, P1.8 | A-be | P1.7, P1.10 | done |
| P1.13 | **`LlamaCppAdapter`** (GGUF): wraps `fit/local_llm`; subprocess with an argument list, output into the job log, cancel | Adapter | internal (`Protocol` + tests) | A-be | P1.9 | done |
| P1.14 | **`OpenAICompatibleAdapter`:** HTTP to a server already running on the machine the user works on (Ollama, LM Studio, SGLang, ExLlamaV2); the endpoint is always local to that machine, never a third-party service | Adapter | internal | A-be | P1.9 | done |
| P1.15 | **First answer:** the user picks an engine and gets a streamed reply; the measured tokens/s is recorded (`record_measurement`) and recalibrates the stored bandwidth | Observer (stream), Strategy (engine) | `P01.15` generate stream | C | P1.3, P1.13 or P1.14 | done |
| P1.16 | **UI: setup wizard and catalog** (family picker, model list with "estimated" fit, download progress) | | uses P1.4 to P1.8 | A-fe | contracts done | done |
| P1.17 | **UI: Machines and engines** (this machine, hardware, engine list, load custom engine, blocked options with reason) | | uses P1.2, P1.9, P1.11 | A-fe | contracts done | done |
| P1.18 | **UI: first answer** (engine choice, streamed reply, measured vs estimated tokens/s) | | uses P1.15 | A-fe | P1.15 | done |
| P1.19 | **`TransformersAdapter`** (PyTorch safetensors, universal fallback; needed by BERT and Laya). After "Done", not blocking it | Adapter | internal | A-be | P1.9 | done |
| P1.28 | **VRAM bandwidth benchmark in Triton:** a Triton kernel pair (`vram_bench.py`, block copy and triad, 256 MiB buffers, `cudaEvent`-style timing through `triton.testing.do_bench` or torch events, median of 50 runs after warm-up) that the profiler daemon runs first in the bandwidth fallback chain; `triton` is an optional dependency (extra `gpu` in `pyproject.toml`, it needs PyTorch with CUDA to allocate and launch), so it returns `None` and the existing sources take over when `triton`, `torch` or a CUDA GPU is missing. Reference: the PyTorch copy test | Strategy (bandwidth sources), Adapter | internal | AM (Opus helps) | P1.1 | done (2026-11-24; measured 287 GB/s on the RTX 3060 Laptop, see `docs/steps/P1.28.md`) |
| P1.20 | **`VLLMAdapter`** (AWQ, GPTQ, FP8, KV cache transfer). After "Done", not blocking it | Adapter | internal | A-be | P1.9 | done |
| P1.18b | **List the finished downloads** (`GET /api/lab/models/downloads`, found missing while building P1.18; extends P1.6) | Service | `P01.6` | C | P1.6 | done |
| P1.21 | **Folder models for Transformers and vLLM:** download a whole safetensors/AWQ/GPTQ folder as one job and let `POST /api/lab/generate` resolve a folder (today `resolve_model` accepts files only, so these two adapters are listed but a generation fails with `engine_start_failed`); register the Transformers factory only when `torch` can be imported. Found by the P1 review | Adapter | extends `P01.6`, `P01.15` | A-be | P1.19, P1.20 | done |
| P1.22 | **Frontend cleanup:** one `openJobStream` (today in `jobs`, `chat` and `setup`) and one engines client shared by `chat` and `machines`; page the downloads list in `chat` (limit 100 today) | | none | A-fe | P1.18 | done |
| P1.23 | **Process tree cleanup on Windows and one shared `engines/process.py`** (Job Object; llama.cpp and vLLM adapters share the helpers). Found by the P1 review | | internal | A-be | P1.13, P1.20 | done |
| P1.25 | **UI for folder models:** download a whole folder from the setup catalog (`kind: folder`), show folders in the Machines and chat lists, offer each model only to the engines that can take it (`modelFile` is `org/name` for a folder); one `ModelDownloadRead` schema and one downloads client shared by `setup`, `machines` and `chat`; one job-event payload parser. Follows P1.21 and the leftovers of P1.22 | | `P01.6`, `P01.15` | A-fe | P1.21, P1.22 | done |
| P1.24 | **End-to-end check of the Done line:** real stack (Postgres, Redis, backend, frontend), a real download, the Machines view, a real answer through two engines, a CUDA run of the Transformers adapter on this machine's GPU; report in `docs/steps/P1.24.md` | | none | C | P1.16 to P1.23 | done (2026-11-22, 2 runs; CUDA, vLLM, POSIX not run) |
| P1.26 | **Fixes from the P1.24 run:** F1 GGUF repos without `config.json` must still download (fit "unknown"), F2 no user-typed served model name, F4 chat template and visible empty answers, F6 first-byte timeout and log in the openai-compatible adapter; then the frontend part by `agy`. Report `docs/steps/P1.26.md` | | `P01.6`, `P01.15` | A-be (Opus), then A-fe | P1.24 | done |
| P1.27 | **Prima risposta and unknown fit (N1 of P1.24 run 2):** do not call `/api/lab/fit` when `fitStatus` is `unknown`, as Setup already does; known limits F3 (`managed` shows "Installato" with no session), F5 (speed estimate assumes GPU on CPU) | | `P01.5` | A-fe | P1.26 | done (N1; F3, F5 stay open) |

**Bandwidth fallback chain (agreed):** (1) the benchmark runs only in the hardware profiler daemon, never in the Flask server, so a CUDA crash cannot take the backend down and the VRAM is freed when the process ends; (2) **PyTorch is optional**, never installed by the app: if `torch` with CUDA is present, a short tensor-copy test measures the real bandwidth (often far below the datasheet on laptop GPUs), otherwise the static `gpu_bandwidth.json` table matched by the `nvidia-smi` name is used; (3) after the first real inference the measured tokens/s recalibrate the stored bandwidth (P1.15). The result is cached in a JSON file in the data directory (DuckDB only starts in P3). Libraries for the P3 evaluation benchmarks are decided in P3.

Done: on a clean machine the user signs up, downloads a model from the Setup catalog, sees it on the Machines view and gets an answer through an engine they selected (P1.0 to P1.18).

### P1b Auth rework (owner, 2026-11-22)

Comes before P2. All in `backend/app/core/auth` (and its migration in the Core DB); security-sensitive, so every backend step is `C` and the phase ends with the `revisore`. SAML is **out of scope** (owner decision). Still one account type, no roles.

| Step | What | Needs | Owner | Status |
|------|------|-------|-------|--------|
| P1b.1 | Password policy at signup: at least 8 characters, one uppercase letter, one special character; same rule in the schema (422) and in the Zod form | P1 | C (+ A-fe form) | done |
| P1b.2 | Email verification code: `Mailer` Protocol with an SMTP adapter (settings from env) and a log fallback for development; signup creates an unverified user and sends a 6-digit code (hash in Redis, 10 min, 5 attempts, resend limit); `POST /api/auth/verify-email` creates the session; login of an unverified user is refused | P1b.1 | C | done |
| P1b.3 | Sign in with Google and GitHub (OAuth 2.0 / OIDC, `state` and PKCE, redirect on localhost): `identities` table; an existing account is linked only when the provider says the email is verified, otherwise the sign-in is refused | P1b.2 | C | done |
| P1b.4 | Screens: signup with the policy hints, code entry, "Continue with Google / GitHub" buttons, error states. Built from the Figma frames (`view/figma/`) with liquid glass; IT/EN radio switch; `attemptsRemaining`, 10 minute client-side expiry, `provider` in the OAuth failure redirect. PR #44; brief and report in `docs/steps/P1b.4*.md` | P1b.1 to P1b.3 contracts | A-fe | done |

Done: a new user signs up with a valid password, receives a code by email, enters it and lands signed in; the same user can sign in with Google or GitHub; a wrong or expired code never opens a session.

### P1c UI redo

Designs are made by the owner in FigCraft (inspired by Hugging Face: smaller elements on screen) and read through the `figcraft` MCP server of `.mcp.json`; `agy` builds the screens from them. Decisions so far (owner, 2026-11-22):

- **First answer moves into the single page of a model:** next to the benchmarks already shown, the page can run one on this machine to see how the model does, and saves the result on that same model card.
- **Weights and download made less problematic:** choosing a weight file and downloading it becomes a simpler flow (detail in the Figma file). It changes `/setup`, not only auth.
- Steps are written when the designs are final and checked against the backend contracts.

First pass (owner, 2026-11-22; built with P1b.4 in PR #44). Designs in `view/figma/`, brief in `docs/steps/P1b.4-brief.md` and `-brief-2.md`.

| Step | What | Needs | Owner | Status |
|------|------|-------|-------|--------|
| P1c.1 | Models browser: family tags in the search bar; fit shows the backend verdict (all on GPU, hybrid, too big, unknown), always marked "estimated", no invented percentage | P1.7 contract | A-fe | done |
| P1c.2 | Model page with "Try on this machine" (reuses the chat generate stream); the result is kept only in component state | P1.18 | A-fe | done (UI only) |
| P1c.3 | Weight download: four states (ready, downloading, done, gated) | P1.5 | A-fe | done (UI only) |
| P1c.4 | Machines restyle; engine and model sections open and close with a button | P1.2 | A-fe | done |
| P1c.5 | TailorAI logo (Horizontal lockup) and favicon; IT/EN dictionaries with a radio switch (`GEMINI.md`, `.claude/rules/frontend.md`) | none | A-fe | done |
| P1c.6 | KLD and Top-1 chart on the model page shown as a placeholder ("Evaluation results arrive with phase P3"); the real data is filled in by P3 | P3 | A-fe | done (placeholder) |
| P1c.7 | Placeholder to fill: save the "try" answer and its measured speed on the model card (needs a table and an endpoint) | P2.4 | C + A-fe | todo |
| P1c.8a | Hugging Face token in the account: store one token per user encrypted at rest (key from env), `GET` says only whether it is set, `PUT` saves it after checking it with the Hub, `DELETE` removes it; the token is never returned or logged; the downloader and the catalog use the user's token before the server `HF_TOKEN`. Security-sensitive: ends with the `revisore` | P1.5 | C | done (PRs 46 and 47; `revisore` done) |
| P1c.8b | Settings page (sidebar "Settings") with a "Hugging Face token" entry (save, replace, remove, status); needs a Figma frame first | P1c.8a | A-fe | done (PRs 46 and 47) |
| P1c.8c | Gated model without a token: when the user starts a download, a notice at the top of the page says in a few words why it cannot start and links to Settings; replaces today's disabled form | P1c.8b | A-fe | done (PRs 46 and 47) |
| P1c.9a | Download speed and time left: the job event gets `bytesPerSecond` and `etaSeconds` (contract change); the download screens show them | P1.5 | C + A-fe | done (PRs 46 and 47) |
| P1c.9b | Catalog filters: parameter-count range and sort on `GET /api/lab/catalog/models`; the Figma filter row becomes real. Can wait until after P2 | P1.5 | A-be + A-fe | todo |
| P1c.9c | Live machine telemetry (CPU %, RAM used, job slots): moved to P11 where a machine agent reads it; until then the numbers are removed from the Machines frame and screen | P11 | A-fe | deferred to P11 |
| P1c.9d | GGUF header metadata (tensor count, key-value count): removed from the download frames; added back when a phase needs it | none | A-fe | dropped for now |
| P1c.10a | "Forgot password": emailed reset code or link (reuses the `Mailer`), single use, short life, rate limited, same answer for unknown emails; screens already in the Figma sign-in frame. Security-sensitive: ends with the `revisore` | P1b.2 | C + A-fe | done (PRs 46 and 47; `revisore` done) |
| P1c.10b | "Keep me signed in on this machine": a longer session lifetime chosen at login (`LoginRequest` gets an optional flag); the contract changes | P1b | C + A-fe | done (PRs 46 and 47; `revisore` done) |
| P1c.10c | Model Tree: dropped by the owner (2026-11-22), not built | none | none | dropped |
| P1c.11 | Check every changed screen with Playwright against the real backend (loading, empty, error, populated); apply the glass look to the app screens if wanted | P1c.1 to P1c.5 | A-fe | todo |

P1c.1 to P1c.5 stay `done`; the `todo` rows are the placeholders and gaps to turn into tasks.

### P2 Post-training quantization

The target format is not fixed to GGUF: it follows the engine the user chose (GGUF for llama.cpp, AWQ/GPTQ/FP8 for vLLM, standard safetensors or a custom post-processing script for other engines). Quantizers and exporters are two plugin contracts (`QuantizerPlugin`, `ExporterPlugin`; the exporter is reused by P6 after the adapter merge).

| Step | What | Needs | Status |
|------|------|-------|--------|
| P2.1 | Immutable recipe schema with a canonical hash (TAILOR-169); the schema already has the optional fields `tensor_overrides` (bits per tensor, used by P5.3) and `pre_transforms` (for example a Hadamard rotation, used by P5.3b), so P5 does not break it | P1.12 | done |
| P2.2 | Plugin contracts `can_handle(recipe)`, `estimate(recipe)`, `execute(job)`, `verify(artifact)` plus declared metadata (formats, calibration none/optional/required, hardware, typical time) and a registry; registering a plugin that misses a method fails at once (TAILOR-171) | P2.1 | done |
| P2.3 | Recipe validity: valid only inside engine capabilities (snapshot) ∩ local GPU architecture ∩ the user's goal; the reason is shown when it is not (TAILOR-172) | P2.1, P1.12 | done |
| P2.4 | **Lab database starts here** (the Core DB already exists from P1.0): `app/db/lab.py`, `migrations/lab`, artifact table (source model, method, size, file hash, recipe hash, format, checksum) | P2.1 | done |
| P2.5 | First vertical slice: a tiny model, a minimal GGUF recipe, a fake quantizer in the tests, the artifact registered (TAILOR-160) | P2.2, P2.4, P1.3 | done |
| P2.6 | GGUF via llama.cpp: convert from the high-precision HF source, importance matrix, quantize with a check (Q4_K_M, Q5_K_S, Q8_0, and the `IQ*` formats such as IQ4_XS); each method a strategy (TAILOR-174, 175) | P2.5 | done |
| P2.6b | **`imatrix.dat` cache:** the importance matrix is stored once per `(model_id, dataset_hash)` and reused when only the format changes (Q4_K_M, then IQ4_XS); the file is on disk, its path, size and SHA-256 in the Lab DB | P2.6 | done |
| P2.7 | AWQ, GPTQ, FP8/INT8 as separate adapters after GGUF, one at a time; calibration is mandatory for AWQ and GPTQ (TAILOR-176, 177). **FP8 done** (folder artifacts with manifest hash, plugin label and output, GPU check, FP8 UI); **AWQ-format and GPTQ-format done with AutoRound** (3 methods, `llmc/`, PR 67 merged; real W8A16 and a real 0.5-1.5B model on 6 GB not checked; `revisore` at phase end pending) | P2.6 | in progress |
| P2.8 | Later: reuse an already measured variant before quantizing again (TAILOR-173) | P3 | todo |
| P2.10 | **Runtime options in the recipe or inference profile:** quantized KV cache type and CUDA graphs, shown only when the engine capability snapshot allows them (P1.12 rule); every value is measured by P3, never assumed | P2.3, P1.12 | done (backend: `RuntimeOptions` + `check_runtime_options`, `cudaGraphs` in capabilities and `GET /api/lab/engines`; PR 63) |
| P2.10b | **Inference profiles, backend (owner, 2026-11-28):** a saved profile = engine + `RuntimeOptions` (KV cache type, CUDA graphs) + context size and sampling (temperature, top_p, top_k); independent of any model; table `inference_profiles` in the Lab DB (migration 0004); CRUD `/api/lab/inference-profiles` that validates the options against the engine capability snapshot (P2.10); contract `contracts/P2.10b.openapi.json`. Chat, evaluation and P3 pick model + profile; a separate responsibility from quantization | P2.10 | A-be | done (PR 65, backend and UI in one merge) |
| P2.10d | **UI: Inference profiles section** (list, create/edit form with the options shown only when the engine allows them, delete); a section of its own, not inside the Quantization page; frame in Figcraft first, owner approval, then code (`GEMINI.md`) | P2.10b | A-fe | done (PR 65, backend and UI in one merge) |
| P2.10c | **llama.cpp declares `cuda_graphs`:** the detection job (P1.10/P1.11) writes `cudaGraphs` in the capability snapshot of the installed llama.cpp build; today only vLLM declares it | P2.10, P1.11 | done |
| P2.9 | **UI:** recipe form (blocked options with reason), live logs, artifact list | contracts done | done |
| P2.9b | **Quantization history:** `quantization_runs` table in the Lab DB and `GET /api/lab/quantizations` (every run with final status, also failed and cancelled; logs reopen through the existing job stream), feeds the History panel of P2.9 | P2.6c | done |
| P2.6d | **GGUF progress:** the GGUF plugin reports stage and percent through `JobContext.set_progress` (convert, calibrate, quantize), so the live job bar moves | P2.6 | done |
| P2.6e | **Converter progress:** the GGUF plugin also moves the bar from the converter's per-tensor lines (total read from the safetensors headers), not only from `Writing: NN%` | P2.6d | done |

Done: a quantized file is produced from a downloaded model, with live logs and stored metadata.

### P3 Evaluation

| Step | What | Needs | Status |
|------|------|-------|--------|
| P3.1 | Reference artifact: Parquet with the top-128 token ids and probabilities per position plus the residual mass `R = 1 - sum(P of the top 128)`, never dense logits; stored once per model and dataset, with the tokenizer hash (TAILOR-136); library only (`app/lab/evaluation/reference`, DuckDB Parquet, `LogitsSource` `Protocol`); the Lab DB table comes with P3.6 | P2.5 | done |
| P3.1b | (AM) **Fused kernel for top-128, residual mass and KL divergence:** from the raw logits on the GPU (softmax, top-128, `R`, KL) so only 128 values per position cross to the CPU; a Triton kernel behind an adapter, tested against the plain PyTorch/NumPy computation of P3.1 and P3.2; optional speed-up, the CPU path stays | P3.1, P3.2 | todo |
| P3.2 | Metrics against the reference: KL divergence declared as a lower bound (`sum P log(P/Q)` over the top 128 plus the residual-mass term), mean, median and P99, Top-1 agreement, perplexity, retention; a different tokenizer hash blocks the comparison (TAILOR-137) | P3.1 | done (PR 72 + 84: KL lower bound, Top-1 as retention, perplexity, `compare`; `TransformersLogitsSource` for safetensors only; loaders done: FP8 and device/dtype policy (PR 86), GGUF through llama-server (PR 87), GPTQ with `auto_round` and AWQ refused on Windows (PR 88); still open before P3.7 is closed: issue 74 (AWQ on Linux/WSL2, vLLM) and 75 (plain folders load on CPU first)) |
| P3.3 | System metrics: TTFT, TPOT (inter-token latency), throughput with P50/P90/P95/P99; request lengths follow the user's own length distribution; optional capacity scan and soak test when the engine exposes its metrics (TAILOR-132, 133, 134) | P1.15 | done (PR 81: TTFT, TPOT, throughput, capacity scan, soak test, client side; llama.cpp declares `max_concurrency`, the OpenAI-compatible adapter does not: issue 82) |
| P3.4 | Reproducibility: before each run an immutable `env_json` (driver, CUDA, engine version and flags, GPU model, commit) and its SHA-256; GPU telemetry (peak VRAM, utilisation, temperature, power) sampled in a non-blocking thread, with the hardware profiler daemon as the source and `pynvml` only if needed (TAILOR-128) | P1.1 | done (PR 80: `env_json` + SHA-256, GPU telemetry sampler over `nvidia-smi`) |
| P3.5 | Standard benchmarks (HellaSwag, HumanEval, MMLU, plus lm-eval, BFCL, RULER) and reproducible LLM-as-a-Judge for user tasks (TAILOR-142); libraries chosen here | P3.1 | doing (P3.5a done, PR 83 + 84: lm-eval over a `LogitsSource`, HellaSwag, MMLU, ARC, datasets by a preparation job and offline runs; HumanEval blocked until D3; P3.5b split in three: P3.5b-1 done (PR 94: `temperature` and `system_prompt` in `GenerationRequest`, used by llama.cpp, OpenAI-compatible and vLLM; `transformers` greedy only), P3.5b-2 done (PR 96: the judge on pairs, built-in rubric 1-5, both orders, invalid replies counted with a 5% limit, JSONL log with SHA-256, records with the judge in `config_hash`); P3.5b-3a the judge as a local job (`machine_id`, local only until P11.2; parallelism with `engine_slots`, resume, partial log, log path confined to the data directory, `judge_same_family` warning) todo; P3.5b-3b the same job on a remote machine, after P11.2: a job runs entirely on one machine, never a mix, todo; P3.5b-4 a judge reached through an API (subscription or router key; adapter with an external address; needs decision D10 and extends D9: data leaves the machine, model id and declared version recorded, cost shown before the run, key encrypted) todo, after P3.5b-3a; BFCL and RULER todo) |
| P3.6 | Results as common measure records (`kpi_id`, value, unit, confidence interval, n, source, config/env/catalog hashes, time) per (model, quantization, dataset). Parquet files in the data directory (written by DuckDB with `COPY ... TO`, no `pyarrow`), DuckDB as the embedded query engine (`read_parquet`), Lab PostgreSQL keeps only path, size and SHA-256 of each file (TAILOR-127) | P2.4, P3.2 | done (PR 90: `evaluation/results`, `result_files` table in migration 0006, `store_records` and `query_for_owner`; service only, no endpoints: P3.8 needs a contract first) |
| P3.7 | Comparison of two artifacts | P3.6 | done (PR 92: `results/compare.py`, a delta per KPI between two (model, quantization) on one dataset from the stored records; blocked on another dataset, catalog hash or unit, other config/env hashes only warn; service only, no endpoints: P3.8 needs a contract first) |
| P3.8 | **UI:** run an evaluation, compare two artifacts, metric differences | contracts done | done (PR 108: `evaluation/api`, `POST /api/lab/evaluations`, `GET /api/lab/evaluations/compare`, screen `features/evaluation`; P3.8b fixes the findings of the P3 review: results matched by artifact SHA-256, `catalog_hash` and `config_hash`, contract) |
| P3.9 | **Wire the rest of P3** (review of 2026-12-04: these modules are used only by tests): judge (`run`, `cost`, `outputs`, `summary`, `pairs`), `metrics/{core,compare}`, `reference/*`, `sources/{gguf_source,fp8,policy}`, `speed/*`, `repro/telemetry`, `engines/adapters/api_chat`. D10 is not enforced until then: nothing stores the API key, shows the notice before a run or writes the judge report; the address check does not resolve DNS. Not part of the scope until 2026-12-13 unless the owner says so; P3 stays open until it is done or cut | P3.8 | todo |

Done: the user compares two quantized artifacts and sees the metric differences.

### P4 Degradation analysis

| Step | What | Needs | Status |
|------|------|-------|--------|
| P4.1 | Task battery on FP16 and quantized models: valid JSON/XML against a schema, multi-step reasoning, long-context retrieval | P3.6 | todo |
| P4.2 | Report which capability breaks first at each quantization level | P4.1 | todo |
| P4.3 | Model Decision Language family (Laya): decision harness with constrained decoding to a closed set of classes, temperature scaling on the label log-probs, adaptive ECE (target 0.05, 10 quantile bins), risk-coverage curve and abstention below a per-class threshold, permutation stability with a flip-rate limit (TAILOR-146, 147, generalised: no HR-specific rules). Not taken from Jira: HR governance and fairness audit (148, 147 second part), Legal suite (144), workspace isolation (129), cloud and ILP tickets | P4.1, P7.1 | todo |
| P4.4 | **UI:** report per artifact, comparable across artifacts | contracts done | todo |

Done: a report per artifact, comparable across artifacts.

### P5 Domain-aware compression

| Step | What | Needs | Status |
|------|------|-------|--------|
| P5.1 | Calibration sets per profile (programmer, finance, HR), imatrix generation; rule: every set mixes about 70% domain data and 30% general text, to avoid a quantization that overfits the domain (the ratio is a setting, and P3 checks general quality) | P3.6 | done (PR 104: `quantization/calibration`, profiles programmer/finance/hr/general, `calibration_data`, migration 0007) |
| P5.2 | **Layer contribution:** run the calibration set and measure, per layer, how much it changes the hidden state (input/output similarity). For MoE models, also expert routing frequency. In a dense transformer every layer runs on every token, so "unused" means low contribution, not skipped | P5.1 | done (PR 113: `quantization/layers`, per-block contribution with hooks on the decoder blocks and a streaming accumulator, memory check before queueing, migration 0009; not verified on a trained model, MoE only when router tensors map one per block) |
| P5.2b | (AM) **Fused Triton kernel for layer metrics:** cosine similarity, L2 norm of the delta and per-channel kurtosis in one reduction on the GPU, without intermediate tensors; behind an adapter, tested against the PyTorch reference of P5.2 | P5.2 | todo |
| P5.3 | Mixed precision per tensor: sensitive tensors (embeddings, `lm_head`, first and last blocks, `v_proj`, `o_proj`) stay high precision; low-contribution layers get stronger compression | P5.2, P2.2 | todo |
| P5.3b | (AM) **Pre-transform by rotation** (QuaRot/SpinQuant idea): a Fast Walsh-Hadamard Transform applied to weight blocks before 4-bit or lower quantization, to spread outliers; written as a Triton kernel (`fwht_rotate.py`, one program per weight block, butterfly stages in registers) behind an adapter, with a plain PyTorch reference to test it against; it is a `pre_transforms` value of the recipe (P2.1) | P5.3, P2.1 | todo |
| P5.4 | Layer removal or compression: experimental, behind an explicit option, always followed by a P3 evaluation | P5.3 | todo |
| P5.4b | **QDA loop (closed-loop quantization agent):** given a hardware budget (VRAM and latency from P1/P9) and a quality threshold (KL divergence and Top-1 from P3), an agent changes the recipe step by step (bits per layer, `tensor_overrides`, `pre_transforms`) and keeps the best result on the domain. Each iteration is a P2 job plus a P3 evaluation; limits: maximum iterations and maximum time, set by the user; the agent only edits recipes, it runs no model-written code (D3 stays untouched). Which model acts as the agent or orchestrator is chosen by the user in the Suite section, through an adapter that offers any model installed on the chosen machine (local or remote) or an API; design it with care when the Suite is built (owner, 2026-12-04) | P5.3, P5.3b, P3.7 | todo |
| P5.5 | **UI** | contracts done | todo |

Done: at equal file size, the domain-aware result has lower KL divergence on the domain set than uniform quantization.

### P6 LoRA / QLoRA tool

Optional. Fine-tune on user data (domain adaptation) or recover quality after P5 compression. Training uses existing libraries (PyTorch based) on the machine the user picks (local, or remote after P11). Stack: Python orchestrates the training loop (PyTorch/PEFT); bitsandbytes (precompiled CUDA kernels) speeds up QLoRA on NVIDIA; custom fused kernels, if ever needed, use Triton (portable to NVIDIA and AMD) behind an adapter.

| Step | What | Needs | Status |
|------|------|-------|--------|
| P6.1 | Hardware gate from D4 on the chosen machine; below the minimum, offer a remote machine | D4 | done (PR 112: `training/gate`, D4 table) |
| P6.2 | Dataset import | P1.3 | done (PR 112: `training/datasets`, migration 0008) |
| P6.3 | LoRA / QLoRA training as a job with live logs | P6.1, P6.2 | todo |
| P6.4 | Adapter merge and export in the format of the engine the user chose (`ExporterPlugin` from P2, GGUF is only one case) | P6.3, P2.2 | todo |
| P6.4b | **Multi-LoRA at runtime:** export the adapter without merging (`convert_lora_to_gguf.py` for llama.cpp) and load several adapters on one `llama-server`, with a `scale` per request; the engine capability snapshot says whether the engine supports it. Used by P8 to run several specialised agents on one GPU | P6.3, P1.13 | todo |
| P6.5 | Evaluation with P3 | P6.4, P3.7 | todo |
| P6.6 | **UI** | contracts done | todo |

Done: a fine-tuned and exported model whose metrics are compared with the base in P3.

### P7 Constrained decoding and verification

| Step | What | Needs | Status |
|------|------|-------|--------|
| P7.1 | Grammar / JSON Schema constrained decoding (GBNF in llama.cpp) | P1.13 | done (PR 105: `generation/constraints`, fields `grammar` and `jsonSchema`) |
| P7.2 | Verification gates: syntax parser, linter, sandboxed execution (D3), retry with dynamic temperature | P7.1, D3 | todo |
| P7.3 | Entropy monitoring of generated tokens | P7.1 | todo |
| P7.4 | **UI** (the parts that need it) | contracts done | todo |

Done: tool calls from a 4-bit model are always valid against the schema.

### P8 Harness (mini software factory)

| Step | What | Needs | Status |
|------|------|-------|--------|
| P8.1 | Sandbox per D3: model-written code is never run outside it | D3 | done (PR 114: `lab/sandbox`, `GET /api/lab/sandbox` with `rootless`, image `backend/sandbox/Dockerfile`; two `revisore` rounds) |
| P8.2 | **Integrate an existing open-source harness** (chosen by the owner, 2026-12-04: DeepSeek Harness `dsh`, github.com/deepseek-ai/deepseek-harness, MIT per its README, alpha 0.2.3, a developer preview with breaking changes expected; still to verify before use: how it can be driven by another app (Python SDK or HTTP), that its custom OpenAI-compatible endpoint setting works, that its commands can run in the D3 container, the LICENSE text and its `SAFETY.md`; pin one exact version) instead of writing an orchestrator: it runs on the machine in use as a controlled process, talks to the model through the engine's OpenAI-compatible endpoint, and runs its commands in the D3 container; the harness belongs to the setup of the machine, with models and engine (owner, 2026-12-04) | P8.1, P7.2 | todo |
| P8.3 | Semantic routing with a small model or embeddings and cosine similarity | P8.2 | dropped: the harness brings its own (owner, 2026-12-04) |
| P8.4 | ReAct loops with typed JSON state; context window management | P8.2 | dropped: the harness brings its own (owner, 2026-12-04) |
| P8.5 | Qualification of a setup: deterministic gates (tests, linters) give a score per configuration | P8.2 | todo |
| P8.6 | **UI** in the style of n8n: a node graph (ReactFlow, not n8n itself: its licence forbids embedding) with one node per step of the harness run, its state, logs and score | contracts done | todo |

Done: the user runs a coding task on their own setup and gets a pass/fail score with logs.

### P9 Fit to this machine

| Step | What | Needs | Status |
|------|------|-------|--------|
| P9.1 | Which model + quantization configurations fit this machine, from P1 and P3 data | P3.6 | todo |
| P9.2 | Constraint solver and Pareto front only if simple filtering is not enough | P9.1 | todo |
| P9.3 | **UI** (partly) | contracts done | todo |

Done: the user sees the configurations their machine can run, with speed and quality.

### P10 KV cache transfer

First: the same model in different precisions. Then: models of one family **with identical K/V shapes** (same layers, kv heads and head dim); a shared family name is not enough.

| Step | What | Needs | Status |
|------|------|-------|--------|
| P10.1 | Same model, different precisions | P1.20 | todo |
| P10.2 | Same family with identical K/V shapes; the check refuses anything else | P10.1 | todo |
| P10.3 | KV cache quantization (FP8 / INT8) and prefix caching | P10.1 | todo |
| P10.4 | Fidelity measured with P3 (KL divergence on outputs after transfer) | P10.1, P3.2 | todo |
| P10.5 | **UI** (partly) | contracts done | todo |

Done: a context prefilled on one model continues on another compatible model with measured fidelity.

### P11 Machines: remote devices

| Step | What | Needs | Status |
|------|------|-------|--------|
| P11.1 | Add, list, rename and remove remote machines next to the local one; status (online, busy) and hardware for each | P1.2, D6 | todo |
| P11.2 | Remote agent and its channel (D6): authenticated, encrypted, accepts only the agent's job types | P11.1 | todo |
| P11.3 | Remote job execution; logs streamed back and shown like local jobs | P11.2, P1.3 | todo |
| P11.4 | Models and artifacts stay on the machine that produced them; moving them between machines is explicit and checked by SHA-256 | P11.2 | todo |
| P11.5 | Parity: every operation of the web app can target a remote machine and uses its resources; fit estimate and engine registry are per machine | P11.3, P2.5 | todo |
| P11.6 | Secrets (`HF_TOKEN`) never copied without the user's choice | P11.2 | todo |
| P11.7 | **UI** | contracts done | todo |
| P11.8a | **Providers: `Protocol`, DTOs, registry and contract:** `backend/app/lab/machines/providers/{protocol,registry}.py`; `MachineProvider` (`metadata`, `validate_credentials`, `list_instances`, `start_instance`, `stop_instance`, `get_connection_info`), immutable DTOs (`ProviderMetadata`, `RemoteInstance`, `ProviderAccountStatus`, `ConnectionInfo`); contract `contracts/P11.providers.openapi.json` | Strategy + Registry, Adapter | `P11.providers` | C | P1.2, D9 | done (merged in PR 47) |
| P11.8b | **Provider credentials:** `app/core/provider_credentials/` (Core DB, like the Hugging Face token), table `provider_credentials` (Core DB, one row per user and provider, JSON encrypted with the P1c.8a cipher), save, read, delete; never returned or logged. Security-sensitive: ends with the `revisore` | Adapter | internal | C | P11.8a, P1c.8a | done (merged in PR 47) |
| P11.8c | **`RunPodAdapter`** (REST API, Pods): the implementer reads the current official docs first; the HTTP client sits behind a small `Protocol` and the tests use a local fake server | Adapter | internal | A-be (Sonnet) | P11.8a | done (merged in PR 47) |
| P11.8d | **`VastAiAdapter`** (REST API v0): same rules as P11.8c | Adapter | internal | A-be (Sonnet) | P11.8a | done (merged in PR 47) |
| P11.8e | **`ModalAdapter`** (Python SDK: `Client.from_credentials`, `Sandbox`): the `modal` package is a new dependency, optional extra; the factory is registered only when it can be imported; a Sandbox has no stop/start, so `supports_stop_start` is false | Adapter | internal | A-be (Opus) | P11.8a | done (merged in PR 47); not tried on the real Modal service |
| P11.8f | **Provider routes** under `/api/lab/machines/providers` (list with `isConnected`, `PUT`/`DELETE` credentials, list instances, start, stop); validation rate-limited like P1c.8a; start and stop are jobs only if they can exceed a request, otherwise plain calls | Router + Service | `P11.providers` | C | P11.8a, P11.8b | done (merged in PR 47) |
| P11.8g | **UI: cloud providers** in Machines: glass tiles that open (hover light), connect with key, instance table with the extra columns and the row detail, start and stop with a cost notice. Frames in `view/figma/machines-providers-glass-*.png`; Terminate, Use and the models list wait for P11.8i and P11.8j | | `P11.providers` | A-fe | P11.8f | done (merged in PR 47, first pass) |
| P11.8h | **Instance details:** the adapters fill the optional `RemoteInstance` fields they can (GPU count, RAM, vCPU, disk, uptime, CUDA image, region, network); when the provider gives no VRAM it comes from `gpu_catalog` (marked "from catalog" in the UI); reports where the provider's docs differ | Adapter | `P11.providers` | A-be (Sonnet) | P11.8c, P11.8d | todo |
| P11.8i | **Terminate an instance:** `terminate_instance` in the `Protocol`, `DELETE /api/lab/machines/providers/{providerId}/instances/{instanceId}` (added to the contract in the same step), adapters; a stopped instance still bills its volume until terminated; the UI asks for a confirmation | Adapter + Router | `P11.providers` | C | P11.8h | todo |
| P11.8j | **Agent status, "Use" and models on the GPU:** needs the D6 agent (P11.2): `agentStatus` (ready, busy, offline), a button Use or Connect to pick the instance as the active machine, and the list of models sharing the GPU with their VRAM; until P11.2 the UI shows Offline and no models | Router + Service | `P11.providers` | C | P11.2 | todo |

Done: the user connects a second machine and runs a quantization and an evaluation on it from the web app, with live logs.
