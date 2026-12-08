"""Python script builders for detached LoRA / QLoRA training inside Google Colab.

Every value coming from `TrainSpec`, locally computed output names, or poll
byte offsets is emitted strictly as a JSON literal at the top of each script;
nothing from user input is ever string-formatted into code.
"""

import json
import math
import re
from dataclasses import dataclass

from app.lab.machines.colab.train.spec import (
    REMOTE_WORK_DIR,
    AdapterFileEntry,
    TrainResult,
    TrainSpec,
    adapter_dirname_for_spec,
    remote_dataset_path,
)

# The Colab Jupyter kernel starts in /content, while the files proxy (/files/...)
# is rooted at '/' and HttpColabApi rejects leading slashes; proxy download paths
# therefore require this prefix.
EXPECTED_REMOTE_CWD: str = "/content"
REMOTE_BASE: str = "content/"
REMOTE_WORKER_PATH: str = f"{REMOTE_WORK_DIR}/worker.py"
REMOTE_LOG_PATH: str = f"{REMOTE_WORK_DIR}/worker.log"
REMOTE_PID_PATH: str = f"{REMOTE_WORK_DIR}/pid"
REMOTE_RESULT_PATH: str = f"{REMOTE_WORK_DIR}/result.json"
REMOTE_ERROR_PATH: str = f"{REMOTE_WORK_DIR}/error.json"
LAUNCHED_MARKER: str = "LAUNCHED "
POLL_MARKER: str = "POLL_STATUS "
ELAPSED_MARKER: str = "ELAPSED "
DEFAULT_POLL_MAX_BYTES: int = 256 * 1024
ELAPSED_INTERVAL_SECONDS: int = 60

MAX_DATASET_BYTES: int = 50 * 1024 * 1024
MAX_DATASET_ROWS: int = 100_000
MAX_RUNTIME_SECONDS: int = 4 * 60 * 60
MAX_TOTAL_STEPS: int = 100_000
MAX_RESULT_FILES: int = 64
MAX_ADAPTER_FILE_BYTES: int = 2 * 1024 * 1024 * 1024
KILL_WAIT_SECONDS: float = 5.0

# Pinned to the exact versions in backend/uv.lock; Colab ships torch.
PIP_BASE_PACKAGES: tuple[str, ...] = (
    "peft==0.22.0",
    "trl==1.19.0",
    "accelerate==1.16.0",
)
PIP_QLORA_PACKAGES: tuple[str, ...] = ("bitsandbytes==0.50.2",)

_SHA256_RE: re.Pattern[str] = re.compile(r"\A[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class ProgressEvent:
    """One training step progress event parsed from the worker log."""

    step: int
    max_steps: int
    loss: float


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _has_control_or_colon(text: str) -> bool:
    return ":" in text or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text)


def _is_safe_relative_posix_path(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path or _has_control_or_colon(path):
        return False
    parts = path.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def parse_progress_line(line: str) -> ProgressEvent | None:
    """Parse one worker JSON progress line or return None for non-progress lines."""
    stripped = line.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        return None
    try:
        data: object = json.loads(stripped)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    step = data.get("step")
    max_steps = data.get("max_steps")
    loss = data.get("loss")
    if (
        not _is_strict_int(step)
        or not _is_strict_int(max_steps)
        or not _is_finite_number(loss)
    ):
        return None
    assert isinstance(step, int) and isinstance(max_steps, int)
    assert isinstance(loss, int | float)
    if step < 0 or max_steps < 0:
        return None
    return ProgressEvent(step=step, max_steps=max_steps, loss=float(loss))


def parse_elapsed_line(line: str) -> int | None:
    """Parse an `ELAPSED <seconds>` soft-warning line or return None."""
    stripped = line.strip()
    if not stripped.startswith(ELAPSED_MARKER):
        return None
    raw_seconds = stripped[len(ELAPSED_MARKER) :]
    if not raw_seconds.isdigit():
        return None
    return int(raw_seconds)


def parse_result_json(raw: str | bytes, adapter_dirname: str) -> TrainResult:
    """Validate and parse the worker's `result.json` payload."""
    if (
        not adapter_dirname
        or "/" in adapter_dirname
        or "\\" in adapter_dirname
        or ".." in adapter_dirname
        or _has_control_or_colon(adapter_dirname)
    ):
        raise ValueError("adapter_dirname must be a safe directory name")
    expected_prefix = f"{REMOTE_WORK_DIR}/{adapter_dirname}/"

    try:
        data: object = json.loads(raw)
    except ValueError as exc:
        raise ValueError("result.json is not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("result.json root must be an object")

    raw_files = data.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        raise ValueError("result.json files must be a non-empty list")
    if len(raw_files) > MAX_RESULT_FILES:
        raise ValueError(f"result.json files exceeds max count ({MAX_RESULT_FILES})")

    entries: list[AdapterFileEntry] = []
    for item in raw_files:
        if not isinstance(item, dict):
            raise ValueError("result.json file entry must be an object")
        path = item.get("path")
        size = item.get("size")
        sha256 = item.get("sha256")
        if (
            not isinstance(path, str)
            or not _is_safe_relative_posix_path(path)
            or not path.startswith(expected_prefix)
        ):
            raise ValueError(
                f"result.json file path must start with {expected_prefix!r}"
            )
        if (
            not _is_strict_int(size)
            or not isinstance(size, int)
            or size < 0
            or size > MAX_ADAPTER_FILE_BYTES
        ):
            raise ValueError(
                "result.json file size must be between 0 and MAX_ADAPTER_FILE_BYTES"
            )
        if not isinstance(sha256, str) or _SHA256_RE.fullmatch(sha256) is None:
            raise ValueError("result.json file sha256 must be 64 lowercase hex chars")
        entries.append(AdapterFileEntry(path=path, size=size, sha256=sha256))

    steps = data.get("steps")
    if not _is_strict_int(steps) or not isinstance(steps, int) or steps < 0:
        raise ValueError("result.json steps must be a non-negative integer")

    raw_loss = data.get("finalLoss")
    if raw_loss is None:
        final_loss: float | None = None
    elif _is_finite_number(raw_loss) and isinstance(raw_loss, int | float):
        final_loss = float(raw_loss)
    else:
        raise ValueError("result.json finalLoss must be a finite number or null")

    return TrainResult(files=tuple(entries), steps=steps, final_loss=final_loss)


_WORKER_BODY: str = """import gc
import hashlib
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from pathlib import Path


class _TerminatedError(Exception):
    pass


class _RuntimeLimitError(Exception):
    pass


def _write_json_atomic(path: Path, payload: dict[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(encoded + "\\n", encoding="utf-8")
    os.replace(tmp_path, path)
    return encoded


def _messages_to_prompt_completion(messages: list[object]) -> dict[str, str]:
    dicts = [m for m in messages if isinstance(m, dict)]
    last_assistant: int | None = None
    for idx, msg in enumerate(dicts):
        if msg.get("role") == "assistant":
            last_assistant = idx
    if last_assistant is None:
        return {
            "prompt": "",
            "completion": "\\n".join(f"{m['role']}: {m['content']}" for m in dicts),
        }
    prompt_lines = [f"{m['role']}: {m['content']}" for m in dicts[:last_assistant]]
    prompt = ("\\n".join(prompt_lines) + "\\n") if prompt_lines else ""
    completion = str(dicts[last_assistant]["content"])
    return {"prompt": prompt, "completion": completion}


def _load_records(
    dataset_path: Path,
    tokenizer: object,
    *,
    max_bytes: int = 50 * 1024 * 1024,
    max_rows: int = 100_000,
) -> list[dict[str, object]]:
    dataset_size = dataset_path.stat().st_size
    if dataset_size > max_bytes:
        raise ValueError(
            f"Dataset exceeds max size ({dataset_size} > {max_bytes} bytes)"
        )
    has_template = bool(getattr(tokenizer, "chat_template", None))
    records: list[dict[str, object]] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            if len(records) >= max_rows:
                raise ValueError(f"Dataset exceeds max rows ({max_rows})")
            row: object = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("Dataset row must be an object.")
            if "messages" in row:
                messages = row["messages"]
                if not isinstance(messages, list):
                    raise ValueError("Dataset messages must be a list.")
                if has_template:
                    records.append({"messages": messages})
                else:
                    records.append(dict(_messages_to_prompt_completion(messages)))
            else:
                records.append(
                    {
                        "prompt": str(row.get("prompt", "")),
                        "completion": str(row.get("completion", "")),
                    }
                )
    return records


def _validate_total_steps(
    num_rows: int,
    epochs: int,
    batch_size: int,
    max_steps: int | None,
    max_total_steps: int,
) -> int:
    estimated = math.ceil(num_rows * epochs / batch_size)
    effective = min(max_steps, estimated) if max_steps is not None else estimated
    if effective > max_total_steps:
        raise ValueError(
            f"Total training steps ({effective}) exceed max ({max_total_steps})"
        )
    return effective


def _collect_adapter_files(
    adapter_dir: Path, base_dir: Path
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for file_path in sorted(p for p in adapter_dir.rglob("*") if p.is_file()):
        hasher = hashlib.sha256()
        with file_path.open("rb") as fh:
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                hasher.update(chunk)
        entries.append(
            {
                "path": file_path.relative_to(base_dir).as_posix(),
                "size": file_path.stat().st_size,
                "sha256": hasher.hexdigest(),
            }
        )
    if not entries:
        raise RuntimeError("No adapter files were produced by training")
    return entries


def _run_pip(
    argv: list[str],
    stop_event: threading.Event,
    timeout_event: threading.Event,
    active_proc: list[subprocess.Popen[str]],
) -> None:
    proc = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    active_proc.append(proc)
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if stop_event.is_set():
                proc.terminate()
                break
        code = proc.wait()
    finally:
        active_proc.clear()
    if timeout_event.is_set():
        raise _RuntimeLimitError("Training exceeded max runtime")
    if stop_event.is_set():
        raise _TerminatedError("Training stopped by SIGTERM")
    if code != 0:
        raise RuntimeError(f"Command {argv[0]} failed with exit code {code}")


def _main() -> None:
    base_dir = Path(os.getcwd())
    work_dir = base_dir / WORK_DIR
    work_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = base_dir / DATASET_PATH
    adapter_dir = work_dir / ADAPTER_DIRNAME
    result_path = base_dir / RESULT_PATH

    stop_event = threading.Event()
    timeout_event = threading.Event()
    done_event = threading.Event()
    active_proc: list[subprocess.Popen[str]] = []

    def _handle_sigterm(_signum: int, _frame: object) -> None:
        stop_event.set()
        for proc in list(active_proc):
            try:
                proc.terminate()
            except OSError:
                pass

    signal.signal(signal.SIGTERM, _handle_sigterm)

    started = time.monotonic()

    def _elapsed_ticker() -> None:
        while not done_event.wait(ELAPSED_INTERVAL_SECONDS):
            elapsed = int(time.monotonic() - started)
            print(f"ELAPSED {elapsed}", flush=True)
            if elapsed >= MAX_RUNTIME_SECONDS:
                timeout_event.set()
                stop_event.set()
                for proc in list(active_proc):
                    try:
                        proc.terminate()
                    except OSError:
                        pass
                break

    ticker = threading.Thread(target=_elapsed_ticker, daemon=True)
    ticker.start()

    model: object | None = None
    trainer: object | None = None
    has_cuda = False
    try:
        if not dataset_path.is_file():
            raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")
        dataset_size = dataset_path.stat().st_size
        if dataset_size > MAX_DATASET_BYTES:
            raise ValueError(
                f"Dataset exceeds max size ({dataset_size} > {MAX_DATASET_BYTES} bytes)"
            )

        print("Installing training dependencies...", flush=True)
        _run_pip(
            [sys.executable, "-m", "pip", "install", "-q", *PIP_PACKAGES],
            stop_event,
            timeout_event,
            active_proc,
        )

        if timeout_event.is_set():
            raise _RuntimeLimitError(
                f"Training exceeded max runtime ({MAX_RUNTIME_SECONDS}s)"
            )
        if stop_event.is_set():
            raise _TerminatedError("Training stopped by SIGTERM")

        import torch
        from datasets import Dataset
        from peft import LoraConfig
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
            TrainerCallback,
            set_seed,
        )
        from trl import SFTConfig, SFTTrainer

        random.seed(SEED)
        set_seed(SEED)
        torch.manual_seed(SEED)
        has_cuda = torch.cuda.is_available()
        if METHOD == "qlora" and not has_cuda:
            raise RuntimeError("QLoRA training requires a CUDA GPU")
        if has_cuda:
            torch.cuda.manual_seed_all(SEED)

        print(f"Loading tokenizer for {HF_REPO}...", flush=True)
        tokenizer = AutoTokenizer.from_pretrained(
            HF_REPO,
            token=False,
            trust_remote_code=False,
        )
        if getattr(tokenizer, "pad_token", None) is None:
            eos = getattr(tokenizer, "eos_token", None)
            if eos is not None:
                tokenizer.pad_token = eos

        records = _load_records(
            dataset_path,
            tokenizer,
            max_bytes=MAX_DATASET_BYTES,
            max_rows=MAX_DATASET_ROWS,
        )
        _validate_total_steps(
            len(records), EPOCHS, BATCH_SIZE, MAX_STEPS, MAX_TOTAL_STEPS
        )
        train_dataset = Dataset.from_list(records)

        # is_bf16_supported() is True on a T4 through emulation: ask the hardware
        use_bf16 = has_cuda and torch.cuda.get_device_capability()[0] >= 8
        use_fp16 = has_cuda and not use_bf16
        compute_dtype = (
            torch.bfloat16
            if use_bf16
            else (torch.float16 if use_fp16 else torch.float32)
        )

        model_kwargs: dict[str, object] = {
            "token": False,
            "trust_remote_code": False,
        }
        if METHOD == "qlora":
            model_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=compute_dtype,
                bnb_4bit_use_double_quant=True,
            )
            if has_cuda:
                model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["dtype"] = compute_dtype

        progress_state: dict[str, int | float | None] = {
            "steps": 0,
            "final_loss": None,
        }

        class _ProgressCallback(TrainerCallback):
            def on_log(
                self,
                args: object,
                state: object,
                control: object,
                logs: dict[str, object] | None = None,
                **kwargs: object,
            ) -> None:
                if not logs or "loss" not in logs:
                    return
                raw_loss = logs["loss"]
                if not isinstance(raw_loss, int | float) or isinstance(raw_loss, bool):
                    return
                step = int(getattr(state, "global_step", 0))
                total = int(getattr(state, "max_steps", 0))
                loss = float(raw_loss)
                progress_state["steps"] = step
                progress_state["final_loss"] = loss
                print(
                    json.dumps(
                        {"step": step, "max_steps": total, "loss": loss},
                        sort_keys=True,
                    ),
                    flush=True,
                )

            def on_step_end(
                self,
                args: object,
                state: object,
                control: object,
                **kwargs: object,
            ) -> None:
                if stop_event.is_set():
                    setattr(control, "should_training_stop", True)

        peft_config = LoraConfig(
            r=RANK,
            lora_alpha=ALPHA,
            target_modules="all-linear",
            task_type="CAUSAL_LM",
            bias="none",
        )

        if timeout_event.is_set():
            raise _RuntimeLimitError(
                f"Training exceeded max runtime ({MAX_RUNTIME_SECONDS}s)"
            )
        if stop_event.is_set():
            raise _TerminatedError("Training stopped by SIGTERM")

        print(f"Downloading public model {HF_REPO}...", flush=True)
        model = AutoModelForCausalLM.from_pretrained(HF_REPO, **model_kwargs)
        if timeout_event.is_set():
            raise _RuntimeLimitError(
                f"Training exceeded max runtime ({MAX_RUNTIME_SECONDS}s)"
            )
        if stop_event.is_set():
            raise _TerminatedError("Training stopped by SIGTERM")

        if adapter_dir.exists():
            shutil.rmtree(adapter_dir)
        adapter_dir.mkdir(parents=True, exist_ok=True)

        sft_config = SFTConfig(
            output_dir=str(adapter_dir),
            num_train_epochs=EPOCHS,
            max_steps=MAX_STEPS if MAX_STEPS is not None else -1,
            per_device_train_batch_size=BATCH_SIZE,
            learning_rate=LEARNING_RATE,
            logging_steps=1,
            logging_strategy="steps",
            save_strategy="no",
            report_to=[],
            seed=SEED,
            data_seed=SEED,
            max_length=MAX_SEQ_LENGTH,
            bf16=use_bf16,
            fp16=use_fp16,
            use_cpu=not has_cuda,
            dataloader_pin_memory=has_cuda,
        )

        trainer = SFTTrainer(
            model=model,
            args=sft_config,
            train_dataset=train_dataset,
            processing_class=tokenizer,
            peft_config=peft_config,
            callbacks=[_ProgressCallback()],
        )
        if timeout_event.is_set():
            raise _RuntimeLimitError(
                f"Training exceeded max runtime ({MAX_RUNTIME_SECONDS}s)"
            )
        if stop_event.is_set():
            raise _TerminatedError("Training stopped by SIGTERM")

        trainer.train()
        if timeout_event.is_set():
            raise _RuntimeLimitError(
                f"Training exceeded max runtime ({MAX_RUNTIME_SECONDS}s)"
            )
        if stop_event.is_set():
            raise _TerminatedError("Training stopped by SIGTERM")

        trained_model = getattr(trainer, "model", None)
        peft_configs = getattr(trained_model, "peft_config", None)
        if isinstance(peft_configs, Mapping):
            default_cfg = peft_configs.get("default")
            if default_cfg is not None:
                default_cfg.base_model_name_or_path = HF_REPO
        save_pretrained = getattr(trained_model, "save_pretrained", None)
        if callable(save_pretrained):
            save_pretrained(str(adapter_dir))
        (adapter_dir / "README.md").unlink(missing_ok=True)

        files = _collect_adapter_files(adapter_dir, base_dir)
        payload: dict[str, object] = {
            "files": files,
            "steps": progress_state["steps"],
            "finalLoss": progress_state["final_loss"],
        }
        encoded = _write_json_atomic(result_path, payload)
        print("RESULT " + encoded, flush=True)
    finally:
        done_event.set()
        del trainer
        del model
        gc.collect()
        if has_cuda:
            import torch as _torch

            _torch.cuda.empty_cache()


try:
    _main()
except _RuntimeLimitError as _exc:
    _base = Path(os.getcwd())
    (_base / WORK_DIR).mkdir(parents=True, exist_ok=True)
    _write_json_atomic(
        _base / ERROR_PATH,
        {"name": "RuntimeLimitError", "message": str(_exc)[:300]},
    )
    sys.exit(1)
except _TerminatedError as _exc:
    _base = Path(os.getcwd())
    (_base / WORK_DIR).mkdir(parents=True, exist_ok=True)
    _write_json_atomic(
        _base / ERROR_PATH,
        {"name": "Terminated", "message": str(_exc)[:300]},
    )
    sys.exit(0)
except Exception as _exc:
    _base = Path(os.getcwd())
    (_base / WORK_DIR).mkdir(parents=True, exist_ok=True)
    _write_json_atomic(
        _base / ERROR_PATH,
        {"name": type(_exc).__name__, "message": str(_exc)[:300]},
    )
    raise
"""

_LAUNCHER_BODY: str = """import json
import os
import subprocess
import sys
from pathlib import Path


def _is_pid_alive(pid_path: Path) -> bool:
    if not pid_path.is_file():
        return False
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    if pid <= 0:
        return False
    if hasattr(os, "waitpid") and hasattr(os, "WNOHANG"):
        try:
            waited_pid, _status = os.waitpid(pid, os.WNOHANG)
            if waited_pid == pid:
                return False
        except OSError:
            pass
    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        try:
            stat_text = proc_stat.read_text(encoding="utf-8", errors="replace")
            rparen = stat_text.rfind(")")
            if rparen != -1:
                fields = stat_text[rparen + 2 :].split()
                if fields and fields[0] == "Z":
                    return False
        except OSError:
            pass
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


cwd_str = os.getcwd()
if os.path.realpath(cwd_str) != os.path.realpath(EXPECTED_CWD):
    raise RuntimeError(
        f"Expected Colab working directory {EXPECTED_CWD!r}, got {cwd_str!r}"
    )

base_dir = Path(cwd_str)
pid_path = base_dir / PID_PATH
if _is_pid_alive(pid_path):
    raise RuntimeError(
        f"Training worker is already running (pid file: {PID_PATH})"
    )

work_dir = base_dir / WORK_DIR
work_dir.mkdir(parents=True, exist_ok=True)
for stale in (RESULT_PATH, ERROR_PATH, PID_PATH):
    (base_dir / stale).unlink(missing_ok=True)

worker_path = base_dir / WORKER_PATH
worker_path.write_text(WORKER_SOURCE, encoding="utf-8")

with (base_dir / LOG_PATH).open("wb") as log_fh:
    proc = subprocess.Popen(
        [sys.executable, "-u", str(worker_path)],
        cwd=cwd_str,
        stdin=subprocess.DEVNULL,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        close_fds=True,
    )

pid_tmp = pid_path.with_suffix(".tmp")
pid_tmp.write_text(f"{proc.pid}\\n", encoding="utf-8")
os.replace(pid_tmp, pid_path)
print(
    "LAUNCHED " + json.dumps({"cwd": cwd_str, "pid": proc.pid}, sort_keys=True),
    flush=True,
)
"""

_POLL_BODY: str = """import json
import os
from pathlib import Path


def _is_pid_alive(pid_path: Path) -> bool:
    if not pid_path.is_file():
        return False
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    if pid <= 0:
        return False
    if hasattr(os, "waitpid") and hasattr(os, "WNOHANG"):
        try:
            waited_pid, _status = os.waitpid(pid, os.WNOHANG)
            if waited_pid == pid:
                return False
        except ChildProcessError:
            pass
        except OSError:
            pass
    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        try:
            stat_text = proc_stat.read_text(encoding="utf-8", errors="replace")
            rparen = stat_text.rfind(")")
            if rparen != -1:
                fields = stat_text[rparen + 2 :].split()
                if fields and fields[0] == "Z":
                    return False
        except OSError:
            pass
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _trim_incomplete_utf8(data: bytes) -> bytes:
    if not data:
        return data
    for back in range(1, min(4, len(data)) + 1):
        b = data[-back]
        if (b & 0x80) == 0:
            return data
        if (b & 0xC0) == 0xC0:
            if (b & 0xE0) == 0xC0:
                expected = 2
            elif (b & 0xF0) == 0xE0:
                expected = 3
            elif (b & 0xF8) == 0xF0:
                expected = 4
            else:
                return data
            if back < expected:
                return data[:-back]
            return data
    return data


base_dir = Path(os.getcwd())
alive = _is_pid_alive(base_dir / PID_PATH)
log_path = base_dir / LOG_PATH
new_offset = LOG_OFFSET
text = ""
if log_path.is_file():
    with log_path.open("rb") as fh:
        fh.seek(LOG_OFFSET)
        raw = fh.read(MAX_READ_BYTES)
    if (alive or len(raw) == MAX_READ_BYTES) and b"\\n" in raw:
        raw = raw[: raw.rfind(b"\\n") + 1]
    else:
        raw = _trim_incomplete_utf8(raw)
    new_offset = LOG_OFFSET + len(raw)
    text = raw.decode("utf-8", errors="replace")

status = {
    "offset": new_offset,
    "alive": alive,
    "has_result": (base_dir / RESULT_PATH).is_file(),
    "has_error": (base_dir / ERROR_PATH).is_file(),
    "log": text,
}
encoded = json.dumps(status, sort_keys=True, ensure_ascii=False)
print("POLL_STATUS " + encoded, flush=True)
"""

_KILL_BODY: str = """import os
import signal
import time
from pathlib import Path


def _is_alive(pid: int) -> bool:
    if hasattr(os, "waitpid") and hasattr(os, "WNOHANG"):
        try:
            waited_pid, _status = os.waitpid(pid, os.WNOHANG)
            if waited_pid == pid:
                return False
        except OSError:
            pass
    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        try:
            stat_text = proc_stat.read_text(encoding="utf-8", errors="replace")
            rparen = stat_text.rfind(")")
            if rparen != -1:
                fields = stat_text[rparen + 2 :].split()
                if fields and fields[0] == "Z":
                    return False
        except OSError:
            pass
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _send_signal(pid: int, sig: int) -> None:
    try:
        if hasattr(os, "killpg"):
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)
    except OSError:
        pass


pid_path = Path(PID_PATH)
if pid_path.is_file():
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pid = 0
    if pid > 0:
        cmdline_path = Path(f"/proc/{pid}/cmdline")
        is_worker = True
        if cmdline_path.is_file():
            try:
                is_worker = b"worker.py" in cmdline_path.read_bytes()
            except OSError:
                is_worker = False
        if is_worker:
            _send_signal(pid, signal.SIGTERM)
            deadline = time.monotonic() + WAIT_SECONDS
            while time.monotonic() < deadline and _is_alive(pid):
                time.sleep(0.1)
            if _is_alive(pid):
                sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
                _send_signal(pid, sigkill)
print("KILLED", flush=True)
"""


def _pip_packages_for_method(method: str) -> list[str]:
    packages = list(PIP_BASE_PACKAGES)
    if method == "qlora":
        packages.extend(PIP_QLORA_PACKAGES)
    return packages


def build_train_script(
    spec: TrainSpec,
    *,
    elapsed_interval_seconds: int = ELAPSED_INTERVAL_SECONDS,
    max_dataset_bytes: int = MAX_DATASET_BYTES,
    max_dataset_rows: int = MAX_DATASET_ROWS,
    max_runtime_seconds: int = MAX_RUNTIME_SECONDS,
    max_total_steps: int = MAX_TOTAL_STEPS,
) -> str:
    """Build the self-contained training worker script run detached on Colab."""
    if elapsed_interval_seconds <= 0:
        raise ValueError("elapsed_interval_seconds must be positive")
    if max_dataset_bytes <= 0:
        raise ValueError("max_dataset_bytes must be positive")
    if max_dataset_rows <= 0:
        raise ValueError("max_dataset_rows must be positive")
    if max_runtime_seconds <= 0:
        raise ValueError("max_runtime_seconds must be positive")
    if max_total_steps <= 0:
        raise ValueError("max_total_steps must be positive")
    adapter_dirname = adapter_dirname_for_spec(spec)
    dataset_path = remote_dataset_path(spec)
    pip_packages = _pip_packages_for_method(spec.method)
    header = "\n".join(
        (
            f"HF_REPO = {json.dumps(spec.hf_repo, ensure_ascii=True)}",
            f"METHOD = {json.dumps(spec.method, ensure_ascii=True)}",
            f"RANK = {json.dumps(spec.rank)}",
            f"ALPHA = {json.dumps(spec.alpha)}",
            f"LEARNING_RATE = {json.dumps(spec.learning_rate)}",
            f"EPOCHS = {json.dumps(spec.epochs)}",
            f"BATCH_SIZE = {json.dumps(spec.batch_size)}",
            f"MAX_SEQ_LENGTH = {json.dumps(spec.max_seq_length)}",
            f"MAX_STEPS = {json.dumps(spec.max_steps)}",
            f"SEED = {json.dumps(spec.seed)}",
            f"DATASET_PATH = {json.dumps(dataset_path, ensure_ascii=True)}",
            f"ADAPTER_DIRNAME = {json.dumps(adapter_dirname, ensure_ascii=True)}",
            f"WORK_DIR = {json.dumps(REMOTE_WORK_DIR, ensure_ascii=True)}",
            f"RESULT_PATH = {json.dumps(REMOTE_RESULT_PATH, ensure_ascii=True)}",
            f"ERROR_PATH = {json.dumps(REMOTE_ERROR_PATH, ensure_ascii=True)}",
            f"PIP_PACKAGES = {json.dumps(pip_packages, ensure_ascii=True)}",
            f"ELAPSED_INTERVAL_SECONDS = {json.dumps(elapsed_interval_seconds)}",
            f"MAX_DATASET_BYTES = {json.dumps(max_dataset_bytes)}",
            f"MAX_DATASET_ROWS = {json.dumps(max_dataset_rows)}",
            f"MAX_RUNTIME_SECONDS = {json.dumps(max_runtime_seconds)}",
            f"MAX_TOTAL_STEPS = {json.dumps(max_total_steps)}",
        )
    )
    return f"{header}\n\n{_WORKER_BODY}"


def build_launcher_script(
    spec: TrainSpec,
    *,
    expected_cwd: str = EXPECTED_REMOTE_CWD,
    worker_source_override: str | None = None,
) -> str:
    """Build the short launcher call that checks cwd and starts the detached worker."""
    worker_source = (
        worker_source_override
        if worker_source_override is not None
        else build_train_script(spec)
    )
    header = "\n".join(
        (
            f"EXPECTED_CWD = {json.dumps(expected_cwd, ensure_ascii=True)}",
            f"WORK_DIR = {json.dumps(REMOTE_WORK_DIR, ensure_ascii=True)}",
            f"WORKER_PATH = {json.dumps(REMOTE_WORKER_PATH, ensure_ascii=True)}",
            f"LOG_PATH = {json.dumps(REMOTE_LOG_PATH, ensure_ascii=True)}",
            f"PID_PATH = {json.dumps(REMOTE_PID_PATH, ensure_ascii=True)}",
            f"RESULT_PATH = {json.dumps(REMOTE_RESULT_PATH, ensure_ascii=True)}",
            f"ERROR_PATH = {json.dumps(REMOTE_ERROR_PATH, ensure_ascii=True)}",
            f"WORKER_SOURCE = {json.dumps(worker_source, ensure_ascii=True)}",
        )
    )
    return f"{header}\n\n{_LAUNCHER_BODY}"


def build_poll_script(offset: int, *, max_bytes: int = DEFAULT_POLL_MAX_BYTES) -> str:
    """Build a tiny poll call reading worker log bytes starting at `offset`."""
    if offset < 0:
        raise ValueError("offset must be non-negative")
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    header = "\n".join(
        (
            f"LOG_OFFSET = {json.dumps(offset)}",
            f"MAX_READ_BYTES = {json.dumps(max_bytes)}",
            f"LOG_PATH = {json.dumps(REMOTE_LOG_PATH, ensure_ascii=True)}",
            f"PID_PATH = {json.dumps(REMOTE_PID_PATH, ensure_ascii=True)}",
            f"RESULT_PATH = {json.dumps(REMOTE_RESULT_PATH, ensure_ascii=True)}",
            f"ERROR_PATH = {json.dumps(REMOTE_ERROR_PATH, ensure_ascii=True)}",
        )
    )
    return f"{header}\n\n{_POLL_BODY}"


def build_kill_script(*, wait_seconds: float = KILL_WAIT_SECONDS) -> str:
    """Build a tiny call that terminates the detached worker process group."""
    if wait_seconds <= 0 or not math.isfinite(wait_seconds):
        raise ValueError("wait_seconds must be positive and finite")
    header = "\n".join(
        (
            f"PID_PATH = {json.dumps(REMOTE_PID_PATH, ensure_ascii=True)}",
            f"WAIT_SECONDS = {json.dumps(wait_seconds)}",
        )
    )
    return f"{header}\n\n{_KILL_BODY}"
