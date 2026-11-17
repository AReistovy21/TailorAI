# Roadmap

Source of truth for **what to build and in which order**. It replaces the Jira backlog and the old C4 model for the new scope: do not create Jira tickets for these phases. The raw idea notes are in `scope.md`; this file is the ordered, actionable version.

If a request conflicts with this file, stop and ask. When a phase changes, edit this file in the same change.

## Product

A local-first lab to run, compress and evaluate language models on the user's own machine. The product has no name yet.

- Everything runs **locally**. No cloud rental, no price scraping.
- **Quantization** tailored to the user's domain, measured against the original model.
- **LoRA / QLoRA** as an optional tool the user can use when needed (domain adaptation, recovery after compression), not as the core.
- A **harness**: a mini software factory where the user's own setup (orchestrator + quantized agents) is tested and qualified.
- **KV cache transfer** between models, first within one family.

## Who builds what

| Agent | Builds | Reads |
|-------|--------|-------|
| Claude Code | `backend/`, ML jobs, adapters, contracts, backend tests | `.claude/CLAUDE.md`, `.claude/rules/` |
| Gemini / Antigravity (`agy`) | `frontend/` only | `GEMINI.md`, `.agents/skills/` |

The backend phase is done when its endpoints are in `contracts/<phase-id>.openapi.json` and tested; the frontend part of the phase starts after that. The contract is the only handoff.

## Status legend

`todo` · `doing` · `done`. Update the table when a phase changes state.

| Id | Phase | UI | Depends on | Status |
|----|-------|----|-----------|--------|
| P0 | Foundations and cleanup | no | none | done |
| P1 | Local setup | yes | P0 | doing |
| P2 | Post-training quantization | yes | P1 | todo |
| P3 | Evaluation | yes | P2 | todo |
| P4 | Degradation analysis | yes | P3 | todo |
| P5 | Domain-aware compression | yes | P3 | todo |
| P6 | LoRA / QLoRA tool | yes | P3, P5 | todo |
| P7 | Constrained decoding and verification | partly | P3 | todo |
| P8 | Harness (mini software factory) | yes | P5, P6, P7 | todo |
| P9 | Fit to this machine | partly | P1, P3 | todo |
| P10 | KV cache transfer | partly | P2, P3 | todo |

Not scheduled (research): non-uniform quantization (AQLM, QuIP#), KV transfer across model families.

## Open decisions

Resolve these in P0 before the phase that needs them.

| Id | Decision | Needed by |
|----|----------|-----------|
| D1 | **Decided (2026-11-17):** new features live in a new section `lab` (`backend/app/lab/<feature>/`) with its own PostgreSQL database (Lab DB, Alembic env `migrations/lab`). `fit` and `suite` keep their databases. | P1 |
| D2 | **Revised (2026-11-17):** no minimum OS or GPU and no fixed engine set. Inference engines are pluggable: llama.cpp is one adapter, and the user can add others (vLLM, AWQ, GPTQ, custom), downloaded from trusted sources or loaded from their own machine. The fit estimate says what the machine can run. | P1 |
| D3 | Sandbox technology to run model-written code (container or restricted process). | P8 |
| D4 | Minimum VRAM to offer LoRA / QLoRA training. | P6 |
| D5 | Product name. | P1 (UI copy) |

## Phases

Each phase lists what to build and what "done" means. A phase ends only with ruff, mypy, pytest (and the frontend checks when it has UI) green.

### P0 Foundations and cleanup

- Rewrite `CLAUDE.md`, `.claude/rules/`, `GEMINI.md`, this file. (in progress)
- Decide D1 to D5 with the owner.
- **Keep:** auth (Suite and Fit login, signup, sessions, CSRF), `suite/jobs` with the SSE stream, `fit/hf_connector`, `fit/local_llm` (llama.cpp adapter), `fit/recommend/gpu_catalog` (GPU specs).
- **Removed (owner approved 2026-11-17), PRs #24 and #25 closed:** recommend-preview endpoint, VRAM math and `FitPipelineConfig`, DuckDB snapshot store, `FIT_CLOUD_*` and the other `fit_config.json` parameters, contracts TAILOR-80 and TAILOR-81. The VRAM math comes back in P1 in a different form.
- Done: docs consistent, decisions recorded here, legacy removed, backend and frontend checks green.

### P1 Local setup

- Two data groups decide whether a model is worth downloading: (1) the **machine components** (GPU, VRAM, RAM, disk, OS: `nvidia-smi`, system info), local only; (2) the **model requirements** read from Hugging Face.
- Model catalog from Hugging Face (browse, filter, download, gated models with `HF_TOKEN`). The user first picks a **family** to search: LLM, BERT, embedding model, or a Model Decision Language (MDL): non-autoregressive "System 1" models that return a choice, score or probability instead of text (Laya, `convaiinnovations/laya`, ModernBERT-large, Apache 2.0, local; Jev is closed and commercial, so it cannot run locally). Only that family's models are fetched.
- On first start, the setup shows only the models the machine can run, judged from each model's requirements on Hugging Face. Not every family or model at once: one family at a time, starting with the ones the user picks.
- Inference engine manager: download from trusted sources (SHA-256 checked) or load from the user's disk; one `Protocol` for all engines; each engine declares its own memory overhead (default 1 GB).
- Engine capability registry: each engine plugin declares per version the weight formats, KV cache types, minimum GPU architecture per format, token probabilities returned and tool-call support; every detection is stored as a snapshot with date and hash in a JSON file in the data directory (no database table in P1; the Lab database arrives with the first artifact table in P2), and a malformed declaration is rejected while the last valid snapshot stays (Jira TAILOR-170).
- Long operations (downloads, installs) as jobs with live logs over SSE.
- Fit estimate per model (pure functions, tested by hand-computed cases): weights from real file size (parameters times bits only when unquantized; MoE uses total parameters for memory and active ones for speed), KV cache from `config.json` (`head_dim` if present), context 4096 and 16-bit KV by default (user can change the context), free VRAM of the local GPU, RAM and disk checks, hybrid offload, and tokens/s only (no TFLOPS). Verdict: all on GPU, hybrid, too big, or unknown when data is missing. Always labelled "estimated"; the measured tokens/s is shown next to it after the first run. Computed on the fly, nothing stored.
- Done: on a clean machine the user downloads a model and gets an answer through an engine they selected.

### P2 Post-training quantization

- GGUF via llama.cpp: convert from the high-precision HF source, compute the importance matrix and quantize with a check (Q4_K_M, Q5_K_S, Q8_0); each method is a strategy (Jira TAILOR-174, 175).
- Quantizer plugin contract `can_handle(recipe)`, `estimate(recipe)`, `execute(job)`, `verify(artifact)` plus declared metadata (formats, calibration none/optional/required, hardware, typical time) and a registry; registering a plugin that misses a method fails at once (TAILOR-171).
- Immutable recipe schema with a canonical hash (TAILOR-169). A recipe is valid only inside the intersection engine capabilities (snapshot) ∩ the local GPU architecture ∩ the user's goal, and the reason is shown when it is not (TAILOR-172).
- First vertical slice: a tiny model, a minimal GGUF recipe, a fake quantizer in the tests, the artifact registered with recipe hash, format, checksum, size and source (TAILOR-160).
- AWQ, GPTQ, FP8/INT8 as separate adapters after GGUF, one at a time; calibration is mandatory for AWQ and GPTQ (TAILOR-176, 177).
- Store each artifact with its metadata: source model, method, size, file hash. Later: reuse an already measured variant before quantizing again (TAILOR-173).
- Done: a quantized file is produced from a downloaded model, with live logs and stored metadata.

### P3 Evaluation

- Reference artifact: Parquet file with the top-128 token ids and probabilities per position plus the residual mass `R = 1 - sum(P of the top 128)`, never dense logits; stored once per model and dataset, with the tokenizer hash (TAILOR-136).
- Metrics against the reference: KL divergence declared as a lower bound (`sum P log(P/Q)` over the top 128 plus the residual-mass term), mean, median and P99, Top-1 agreement, perplexity, retention. A different tokenizer hash blocks the comparison (TAILOR-137).
- System metrics: TTFT, TPOT (inter-token latency), throughput with P50/P90/P95/P99; request lengths follow the user's own length distribution; optional capacity scan and soak test when the engine exposes its metrics (TAILOR-132, 133, 134).
- Reproducibility: before each run capture an immutable `env_json` (driver, CUDA, engine version and flags, GPU model, commit) and its SHA-256; GPU telemetry (peak VRAM, utilisation, temperature, power) sampled in a non-blocking thread, with the hardware profiler daemon as the source and `pynvml` only if needed (TAILOR-128).
- Standard benchmarks (HellaSwag, HumanEval, MMLU, plus lm-eval, BFCL, RULER) and reproducible LLM-as-a-Judge for user tasks (TAILOR-142).
- Results stored per (model, quantization, dataset) as common measure records (`kpi_id`, value, unit, confidence interval, n, source, config/env/catalog hashes, time), so two artifacts can be compared (TAILOR-127).
- Storage: Parquet files on disk in the data directory (one per model, quantization and dataset, written by DuckDB with `COPY ... TO`, so no `pyarrow`); DuckDB as the embedded query engine over them (`read_parquet`); the Lab PostgreSQL keeps only path, size and SHA-256 of each file.
- Done: the user compares two quantized artifacts and sees the metric differences.

### P4 Degradation analysis

- Task battery run on FP16 and quantized models: valid JSON/XML against a schema, multi-step reasoning, long-context retrieval.
- Report which capability breaks first at each quantization level.
- Model Decision Language family (Laya): decision harness with constrained decoding to a closed set of classes, temperature scaling on the label log-probs, adaptive ECE (target 0.05, 10 quantile bins), risk-coverage curve and abstention below a per-class threshold, permutation stability with a flip-rate limit (TAILOR-146, 147, generalised: no HR-specific rules). Not taken from Jira: HR governance and fairness audit (148, 147 second part), Legal suite (144), workspace isolation (129), cloud and ILP tickets.
- Done: a report per artifact, comparable across artifacts.

### P5 Domain-aware compression

- Calibration sets per profile (programmer, finance, HR), imatrix generation.
- **Layer contribution:** run the calibration set and measure, per layer, how much it changes the hidden state (input/output similarity). For MoE models, also expert routing frequency. In a dense transformer every layer runs on every token, so "unused" means low contribution, not skipped.
- Mixed precision per tensor: sensitive tensors (embeddings, `lm_head`, first and last blocks, `v_proj`, `o_proj`) stay high precision; low-contribution layers get stronger compression.
- Layer removal or compression: experimental, behind an explicit option, always followed by a P3 evaluation.
- Done: at equal file size, the domain-aware result has lower KL divergence on the domain set than uniform quantization.

### P6 LoRA / QLoRA tool

- Optional. Fine-tune on user data (domain adaptation) or recover quality after P5 compression.
- Local training with existing libraries; check hardware against D4 before starting.
- Dataset import, adapter merge, export to GGUF, evaluation with P3.
- Done: a fine-tuned and exported model whose metrics are compared with the base in P3.

### P7 Constrained decoding and verification

- Grammar / JSON Schema constrained decoding (GBNF in llama.cpp).
- Verification gates: syntax parser, linter, sandboxed execution, retry with dynamic temperature.
- Entropy monitoring of generated tokens.
- Done: tool calls from a 4-bit model are always valid against the schema.

### P8 Harness (mini software factory)

- Orchestrator model plus quantized agents running a task pipeline (implement, test, review) as a DAG.
- Semantic routing with a small model or embeddings and cosine similarity.
- ReAct loops with typed JSON state; context window management.
- Qualification of a setup: deterministic gates (tests, linters) give a score per configuration.
- Sandbox per D3: model-written code is never run outside it.
- Done: the user runs a coding task on their own setup and gets a pass/fail score with logs.

### P9 Fit to this machine

- Which model + quantization configurations fit this machine, from P1 and P3 data.
- Constraint solver and Pareto front only if simple filtering is not enough.
- Done: the user sees the configurations their machine can run, with speed and quality.

### P10 KV cache transfer

- First: the same model in different precisions. Then: models of one family **with identical K/V shapes** (same layers, kv heads and head dim); a shared family name is not enough.
- KV cache quantization (FP8 / INT8) and prefix caching.
- Fidelity measured with P3 (KL divergence on outputs after transfer).
- Done: a context prefilled on one model continues on another compatible model with measured fidelity.
