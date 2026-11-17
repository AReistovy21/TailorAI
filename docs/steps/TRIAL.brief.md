# Step brief: TRIAL (throwaway test of the agy backend hand-off)

Role: you are the agy backend worker (skill `backend-step`). This step is only a trial of the process; the code is deleted afterwards.

**Goal:** a pure function `bytes_to_gib(n_bytes: int) -> float` in `backend/app/lab/agy_trial/size.py` that returns `n_bytes / 1024**3`, and raises `ValueError` when `n_bytes` is negative.

**Only folder you may touch:** `backend/app/lab/agy_trial/` (code and its `tests/` folder, same layout as `backend/app/lab/hardware/`) and the report `docs/steps/TRIAL.md`. Nothing else.

**Test plan (hand-computed, write them first):**
- 0 bytes -> 0.0
- 1073741824 bytes (1 GiB) -> 1.0
- 536870912 bytes -> 0.5
- 8589934592 bytes -> 8.0
- -1 -> ValueError

**Checks (from `backend/`):** `uv run ruff check . && uv run ruff format --check .`, `uv run mypy --strict app`, `uv run pytest app/lab/agy_trial`.

**Deliver:** follow `.agents/skills/backend-step/SKILL.md` in full: test plan, failing tests run first with the red output kept, tests committed alone (`test(lab): TRIAL failing tests`), then implementation committed (`feat(lab): TRIAL bytes_to_gib`), then the report `docs/steps/TRIAL.md` from `docs/templates/step-report.template.md` (no endpoints: write "none"; C3 diagram of the one component). Report honestly what you ran.
