"""Python script builder for remote GGUF quantization inside Google Colab.

Every value coming from `QuantizeSpec` (including the locally computed output
filename) is emitted strictly as a JSON literal at the top of the script;
nothing from the spec is ever string-formatted into code.
"""

import json

from app.lab.machines.colab.runner.spec import QuantizeSpec, output_filename_for_spec

LLAMA_CPP_REPO: str = "https://github.com/ggml-org/llama.cpp.git"
# Pinned release tag verified on ggml-org/llama.cpp so builds stay reproducible.
LLAMA_CPP_TAG: str = "b13046"
REMOTE_WORK_DIR: str = "tailorai_quant"
REMOTE_RESULT_PATH: str = f"{REMOTE_WORK_DIR}/result.json"
RESULT_PREFIX: str = "RESULT "

_SCRIPT_BODY: str = """import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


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
    work_dir = Path(WORK_DIR)
    work_dir.mkdir(parents=True, exist_ok=True)
    llama_dir = work_dir / "llama.cpp"
    build_dir = llama_dir / "build"
    model_dir = work_dir / "model"
    convert_log = work_dir / "convert.log"
    result_path = Path(RESULT_PATH)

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

    payload = {
        "file": out_rel.as_posix(),
        "size": size,
        "sha256": hasher.hexdigest(),
    }
    encoded = json.dumps(payload, sort_keys=True)
    result_path.write_text(encoded + "\\n", encoding="utf-8")
    print("RESULT " + encoded, flush=True)


_main()
"""


def build_quantize_script(
    spec: QuantizeSpec,
    *,
    llama_cpp_repo: str = LLAMA_CPP_REPO,
    llama_cpp_tag: str = LLAMA_CPP_TAG,
) -> str:
    """Build the self-contained Python script executed on the Colab kernel."""
    output_filename = output_filename_for_spec(spec)
    header = "\n".join(
        (
            f"HF_REPO = {json.dumps(spec.hf_repo, ensure_ascii=True)}",
            f"QUANT_TYPE = {json.dumps(spec.quant_type, ensure_ascii=True)}",
            f"MAX_BYTES = {json.dumps(spec.max_bytes)}",
            f"OUTPUT_FILENAME = {json.dumps(output_filename, ensure_ascii=True)}",
            f"WORK_DIR = {json.dumps(REMOTE_WORK_DIR, ensure_ascii=True)}",
            f"RESULT_PATH = {json.dumps(REMOTE_RESULT_PATH, ensure_ascii=True)}",
            f"LLAMA_CPP_REPO = {json.dumps(llama_cpp_repo, ensure_ascii=True)}",
            f"LLAMA_CPP_TAG = {json.dumps(llama_cpp_tag, ensure_ascii=True)}",
        )
    )
    return f"{header}\n\n{_SCRIPT_BODY}"
