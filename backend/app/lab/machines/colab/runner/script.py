"""Python script builders for detached GGUF quantization inside Google Colab.

Every value coming from `QuantizeSpec`, the locally computed output filename,
or poll byte offsets is emitted strictly as a JSON literal at the top of each
script; nothing from user input is ever string-formatted into code.
"""

import json

from app.lab.machines.colab.runner.spec import QuantizeSpec, output_filename_for_spec

LLAMA_CPP_REPO: str = "https://github.com/ggml-org/llama.cpp.git"
# Pinned release tag verified on ggml-org/llama.cpp so builds stay reproducible.
LLAMA_CPP_TAG: str = "b13046"
# The Colab Jupyter kernel starts in /content, while the files proxy (/files/...)
# is rooted at '/' and HttpColabApi rejects leading slashes; proxy download paths
# therefore require this prefix.
EXPECTED_REMOTE_CWD: str = "/content"
REMOTE_BASE: str = "content/"
REMOTE_WORK_DIR: str = "tailorai_quant"
REMOTE_WORKER_PATH: str = f"{REMOTE_WORK_DIR}/worker.py"
REMOTE_LOG_PATH: str = f"{REMOTE_WORK_DIR}/worker.log"
REMOTE_PID_PATH: str = f"{REMOTE_WORK_DIR}/pid"
REMOTE_RESULT_PATH: str = f"{REMOTE_WORK_DIR}/result.json"
REMOTE_ERROR_PATH: str = f"{REMOTE_WORK_DIR}/error.json"
LAUNCHED_MARKER: str = "LAUNCHED "
POLL_MARKER: str = "POLL_STATUS "
DEFAULT_POLL_MAX_BYTES: int = 256 * 1024

_WORKER_BODY: str = """import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _write_json_atomic(path: Path, payload: dict[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(encoded + "\\n", encoding="utf-8")
    os.replace(tmp_path, path)
    return encoded


def _run(
    argv: list[str],
    *,
    cwd: Path | None = None,
    log_file: Path | None = None,
) -> None:
    if log_file is not None:
        with log_file.open("w", encoding="utf-8") as fh:
            proc = subprocess.Popen(
                argv,
                cwd=str(cwd) if cwd is not None else None,
                stdout=fh,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            code = proc.wait()
        if code != 0:
            tail = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
            for line in tail[-20:]:
                sys.stdout.write(line + "\\n")
            sys.stdout.flush()
            raise RuntimeError(f"Command {argv[0]} failed with exit code {code}")
        return

    proc = subprocess.Popen(
        argv,
        cwd=str(cwd) if cwd is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"Command {argv[0]} failed with exit code {code}")


def _find_quantize_binary(build_dir: Path) -> Path:
    for candidate in (
        build_dir / "bin" / "llama-quantize",
        build_dir / "llama-quantize",
    ):
        if candidate.is_file():
            return candidate
    raise RuntimeError("llama-quantize binary was not produced by cmake")


def _main() -> None:
    base_dir = Path(os.getcwd())
    work_dir = base_dir / WORK_DIR
    work_dir.mkdir(parents=True, exist_ok=True)
    llama_dir = work_dir / "llama.cpp"
    build_dir = llama_dir / "build"
    model_dir = work_dir / "model"
    convert_log = work_dir / "convert.log"
    result_path = base_dir / RESULT_PATH

    if not llama_dir.exists():
        print(f"Cloning llama.cpp at tag {LLAMA_CPP_TAG}...", flush=True)
        _run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--branch",
                LLAMA_CPP_TAG,
                "--single-branch",
                "--",
                LLAMA_CPP_REPO,
                str(llama_dir),
            ]
        )

    print("Installing converter dependencies...", flush=True)
    # Colab ships PyTorch; install only the pinned converter dependencies.
    _run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "huggingface_hub>=0.34,<1",
            "sentencepiece>=0.2,<1",
            "protobuf<5",
            "transformers==4.57.6",
            str(llama_dir / "gguf-py"),
        ]
    )

    print("Building llama-quantize...", flush=True)
    _run(
        [
            "cmake",
            "-S",
            ".",
            "-B",
            "build",
            "-DLLAMA_BUILD_TESTS=OFF",
            "-DLLAMA_BUILD_EXAMPLES=OFF",
            "-DLLAMA_BUILD_SERVER=OFF",
            "-DLLAMA_CURL=OFF",
            "-DGGML_CUDA=OFF",
        ],
        cwd=llama_dir,
    )
    _run(
        [
            "cmake",
            "--build",
            "build",
            "--config",
            "Release",
            "--target",
            "llama-quantize",
            "-j",
            str(os.cpu_count() or 2),
        ],
        cwd=llama_dir,
    )
    quantize_bin = _find_quantize_binary(build_dir)

    if model_dir.exists():
        shutil.rmtree(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)

    from huggingface_hub import snapshot_download

    print(f"Downloading public model {HF_REPO}...", flush=True)
    snapshot_download(
        repo_id=HF_REPO,
        local_dir=str(model_dir),
        token=False,
        allow_patterns=[
            "*.safetensors",
            "*.json",
            "*.model",
            "*.txt",
            "tokenizer*",
        ],
    )

    f16_path = work_dir / f"{OUTPUT_FILENAME}.f16.gguf"
    out_rel = work_dir / OUTPUT_FILENAME

    print(
        f"Converting weights to F16 GGUF (log: {convert_log.as_posix()})...",
        flush=True,
    )
    _run(
        [
            sys.executable,
            str(llama_dir / "convert_hf_to_gguf.py"),
            str(model_dir),
            "--outfile",
            str(f16_path),
            "--outtype",
            "f16",
        ],
        log_file=convert_log,
    )
    print("F16 GGUF conversion finished.", flush=True)

    print(f"Quantizing to {QUANT_TYPE}...", flush=True)
    _run(
        [
            str(quantize_bin),
            str(f16_path),
            str(out_rel),
            QUANT_TYPE,
        ]
    )

    if f16_path.exists():
        f16_path.unlink()

    size = out_rel.stat().st_size
    if size <= 0:
        raise RuntimeError("Quantized GGUF file is empty")
    if size > MAX_BYTES:
        raise RuntimeError(f"Quantized GGUF exceeds size cap ({size} > {MAX_BYTES})")

    hasher = hashlib.sha256()
    with out_rel.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)

    payload: dict[str, object] = {
        "file": f"{WORK_DIR}/{OUTPUT_FILENAME}",
        "size": size,
        "sha256": hasher.hexdigest(),
    }
    encoded = _write_json_atomic(result_path, payload)
    print("RESULT " + encoded, flush=True)


try:
    _main()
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

cwd_str = os.getcwd()
base_dir = Path(cwd_str)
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

pid_path = base_dir / PID_PATH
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
from pathlib import Path

pid_path = Path(PID_PATH)
if pid_path.is_file():
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pid = 0
    if pid > 0:
        try:
            if hasattr(os, "killpg"):
                os.killpg(pid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
print("KILLED", flush=True)
"""


def build_quantize_script(
    spec: QuantizeSpec,
    *,
    llama_cpp_repo: str = LLAMA_CPP_REPO,
    llama_cpp_tag: str = LLAMA_CPP_TAG,
) -> str:
    """Build the self-contained worker script run as a detached process on Colab."""
    output_filename = output_filename_for_spec(spec)
    header = "\n".join(
        (
            f"HF_REPO = {json.dumps(spec.hf_repo, ensure_ascii=True)}",
            f"QUANT_TYPE = {json.dumps(spec.quant_type, ensure_ascii=True)}",
            f"MAX_BYTES = {json.dumps(spec.max_bytes)}",
            f"OUTPUT_FILENAME = {json.dumps(output_filename, ensure_ascii=True)}",
            f"WORK_DIR = {json.dumps(REMOTE_WORK_DIR, ensure_ascii=True)}",
            f"RESULT_PATH = {json.dumps(REMOTE_RESULT_PATH, ensure_ascii=True)}",
            f"ERROR_PATH = {json.dumps(REMOTE_ERROR_PATH, ensure_ascii=True)}",
            f"LLAMA_CPP_REPO = {json.dumps(llama_cpp_repo, ensure_ascii=True)}",
            f"LLAMA_CPP_TAG = {json.dumps(llama_cpp_tag, ensure_ascii=True)}",
        )
    )
    return f"{header}\n\n{_WORKER_BODY}"


def build_launcher_script(
    spec: QuantizeSpec,
    *,
    llama_cpp_repo: str = LLAMA_CPP_REPO,
    llama_cpp_tag: str = LLAMA_CPP_TAG,
    worker_source_override: str | None = None,
) -> str:
    """Build the short launcher call that writes and starts the detached worker."""
    worker_source = (
        worker_source_override
        if worker_source_override is not None
        else build_quantize_script(
            spec,
            llama_cpp_repo=llama_cpp_repo,
            llama_cpp_tag=llama_cpp_tag,
        )
    )
    header = "\n".join(
        (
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


def build_kill_script() -> str:
    """Build a tiny call that terminates the detached worker process group."""
    header = f"PID_PATH = {json.dumps(REMOTE_PID_PATH, ensure_ascii=True)}"
    return f"{header}\n\n{_KILL_BODY}"
