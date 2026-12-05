"""GGUF quantizer plugin: convert to F16, optional imatrix, then quantize (llama.cpp).

The tools run as subprocesses with an argument list; paths come from the resolvers,
the recipe hash and the tools directory, never from raw user text.
"""

import contextlib
import json
import re
import subprocess
import sys
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.engines.process import ProcessTree, pump
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.datasets import copy_hashing
from app.lab.quantization.imatrix import ImatrixCache, ImatrixKey, source_fingerprint
from app.lab.recipes.schema import Recipe

CommandRunner = Callable[
    [Sequence[str], Callable[[str], None], Callable[[], bool]], int
]

_POLL_S = 0.2
_MAGIC = b"GGUF"
_WEIGHT_SUFFIXES = (".safetensors", ".bin")
_TYPICAL_SECONDS = 600
_MAX_HEADER = 100 * 1024 * 1024  # a bad file must not make us allocate gigabytes

# Approximate bits per weight, from the llama.cpp `llama-quantize --help` table
# (tools/quantize/README.md). Adding a format = adding a row.
FORMATS: dict[str, float] = {
    "Q4_K_M": 4.89,
    "Q5_K_S": 5.54,
    "Q8_0": 8.50,
    "IQ4_XS": 4.25,
}

# Map bit widths to llama.cpp tensor types; adding a type = adding a row.
BITS_TO_GGUF_TYPE: dict[int, str] = {
    2: "q2_k",
    3: "q3_k",
    4: "q4_k",
    5: "q5_k",
    6: "q6_k",
    8: "q8_0",
    16: "f16",
}


@dataclass(frozen=True)
class LlamaCppTools:
    python: str
    convert_script: Path
    quantize: Path
    imatrix: Path


def run_command(
    argv: Sequence[str], log: Callable[[str], None], is_cancelled: Callable[[], bool]
) -> int:
    """Run `argv`, log each line, return the exit code; a cancel kills the tree."""
    tree = ProcessTree([str(a) for a in argv])
    assert tree.process.stdout is not None  # piped by ProcessTree
    reader = threading.Thread(target=pump, args=(tree.process.stdout, log))
    reader.start()
    try:
        while True:
            try:
                return tree.process.wait(_POLL_S)
            except subprocess.TimeoutExpired:
                if is_cancelled():
                    tree.stop()
                    return tree.process.returncode or 1
    finally:
        tree.stop()  # also on interrupt; idempotent after a normal exit
        reader.join()


class GgufQuantizer:
    metadata = PluginMetadata(
        method="gguf",
        formats=frozenset(FORMATS),
        calibration="optional",
        hardware="cpu",
        typical_seconds=_TYPICAL_SECONDS,
    )

    def __init__(
        self,
        tools: LlamaCppTools,
        runner: CommandRunner,
        work_dir: Path,
        resolve_source: Callable[[str], Path],
        resolve_dataset: Callable[[str], Path],
        cache: ImatrixCache | None = None,
    ) -> None:
        self.tools = tools
        self._cache = cache
        self._runner = runner
        self._work_dir = work_dir
        self._resolve_source = resolve_source
        self._resolve_dataset = resolve_dataset

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.method == "gguf" and recipe.format in FORMATS

    def estimate(self, recipe: Recipe) -> Estimate:
        source = self._resolve_source(recipe.source_model)
        f16_bytes = sum(
            f.stat().st_size
            for f in source.rglob("*")
            if f.is_file() and f.suffix in _WEIGHT_SUFFIXES
        )
        size = int(f16_bytes * FORMATS[recipe.format] / 16)
        # shortcut: fixed duration, scale it by size once P3 measures real runs
        return Estimate(size_bytes=size, seconds=_TYPICAL_SECONDS)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        if not self.can_handle(recipe):
            raise DomainError(
                "quantizer_not_found", "The GGUF quantizer cannot run this recipe."
            )
        self._work_dir.mkdir(parents=True, exist_ok=True)
        stem = f"{recipe.hash()[:12]}.{job.job_id.hex[:8]}"  # unique per run
        f16 = self._work_dir / f"{stem}.f16.gguf"
        imatrix = self._work_dir / f"{stem}.imatrix.dat"
        data_copy = self._work_dir / f"{stem}.dataset.txt"
        out = self._work_dir / f"{stem}.{recipe.format}.gguf"
        source = self._resolve_source(recipe.source_model)
        tools = self.tools
        # stage bounds inside 0-99; 100 is set by the job runner on success
        cut = (35, 65) if recipe.calibration_dataset is not None else (50, 50)
        try:
            self._run(
                "convert_hf_to_gguf.py",
                [tools.python, str(tools.convert_script), str(source)]
                + ["--outfile", str(f16), "--outtype", "f16"],
                job,
                _Stage(job, 0, cut[0], "Converting to F16", _count_tensors(source)),
            )
            quantize = [str(tools.quantize)]
            if recipe.calibration_dataset is not None:
                dataset = self._resolve_dataset(recipe.calibration_dataset)
                key = cached = None
                if self._cache is not None:
                    # hash the copy imatrix reads, so the key matches the content
                    digest = copy_hashing(dataset, data_copy)
                    dataset = data_copy
                    key = ImatrixKey(
                        recipe.source_model, digest, source_fingerprint(source)
                    )
                    cached = self._cached(key, job)
                if cached is not None:
                    message = "Reusing cached importance matrix"
                    job.log(message)
                    _Stage(job, cut[0], cut[1], message).advance(1, 1)
                    quantize += ["--imatrix", str(cached)]
                else:
                    self._run(
                        "llama-imatrix",
                        [str(tools.imatrix), "-m", str(f16), "-f", str(dataset)]
                        + ["-o", str(imatrix)],
                        job,
                        _Stage(job, cut[0], cut[1], "Calibrating with llama-imatrix"),
                    )
                    if key is not None:
                        self._store(key, imatrix, job)
                    quantize += ["--imatrix", str(imatrix)]
            for pattern, bits in recipe.tensor_overrides.items():
                gguf_type = BITS_TO_GGUF_TYPE.get(bits)
                if gguf_type is None:
                    raise DomainError(
                        "override_bits_unsupported",
                        f"Unsupported override bit width: {bits}.",
                    )
                quantize += ["--tensor-type", f"{pattern}={gguf_type}"]
            self._run(
                "llama-quantize",
                [*quantize, str(f16), str(out), recipe.format],
                job,
                _Stage(job, cut[1], 99, f"Quantizing to {recipe.format}"),
            )
        except BaseException:
            _remove(out)
            raise
        finally:
            _remove(f16)
            _remove(imatrix)
            _remove(data_copy)
        return out

    def _cached(self, key: ImatrixKey, job: JobContext) -> Path | None:
        assert self._cache is not None  # only called with a cache
        try:
            return self._cache.get(key)
        except Exception:  # noqa: BLE001  # a cache error is a miss, never a failure
            job.log("Could not read the importance matrix cache")
            return None

    def _store(self, key: ImatrixKey, imatrix: Path, job: JobContext) -> None:
        assert self._cache is not None  # only called with a cache
        try:
            self._cache.put(key, imatrix)
        except Exception:  # noqa: BLE001  # the run goes on with its own matrix
            job.log("Could not store the importance matrix in the cache")

    def verify(self, artifact: Path) -> bool:
        try:
            with artifact.open("rb") as f:
                return f.read(len(_MAGIC)) == _MAGIC
        except OSError:
            return False

    def _run(
        self, name: str, argv: list[str], job: JobContext, stage: "_Stage"
    ) -> None:
        code = self._runner(argv, stage.log, job.is_cancelled)
        if code != 0:
            raise DomainError("quantization_failed", f"{name} failed (exit {code}).")
        stage.advance(1, 1)


# Real lines (llama.cpp b-series, 2026-11): the converter prints one
# `INFO:hf-to-gguf:blk.0.attn_norm.weight,    torch.bfloat16 --> F32, shape = ...`
# per tensor, then tqdm `Writing:  21%|##  | ...`; llama-quantize
# `[   1/ 311] output.weight ...`; llama-imatrix `computing over 15 chunks, ...`
# then `[1]1.0083,[2]1.0060,...` per pass.
_CONVERTED = re.compile(r"^INFO:hf-to-gguf:\S+,\s+torch\.\w+ --> ")
_PERCENT = re.compile(r"Writing:\s*(\d+)%")
_TENSOR = re.compile(r"^\[\s*(\d+)/\s*(\d+)\]")
_CHUNKS = re.compile(r"computing over (\d+) chunks")
_CHUNK_DONE = re.compile(r"\[(\d+)\]\d")
# Measured on qwen3-0.6b (52 s): `Writing:` runs over the last 26% of the convert,
# everything before it (torch start-up, the tensor lines, the tokenizer) over 74%.
_TENSOR_SHARE = 75


class _Stage:
    """One tool's slice of the 0-99 bar, moved by its output; never goes back."""

    def __init__(
        self, job: JobContext, start: int, end: int, message: str, tensors: int = 0
    ) -> None:
        self._job = job
        self._start = start
        self._end = end
        self._message = message
        self._value = start
        self._chunks = 0
        self._tensors = tensors  # 0 = unknown: tensor lines are ignored
        self._converted = 0
        job.set_progress(start, message)

    def log(self, line: str) -> None:
        self._job.log(line)
        with contextlib.suppress(Exception):  # a parse error must not stop the run
            self._parse(line)

    def advance(self, done: int, total: int) -> None:
        if total <= 0:
            return
        value = self._start + (self._end - self._start) * min(done, total) // total
        if value > self._value:
            self._value = value
            self._job.set_progress(value, self._message)

    def _parse(self, line: str) -> None:
        if m := _PERCENT.search(line):
            if self._tensors:  # tensor lines own the first part of the stage
                share = 100 - _TENSOR_SHARE
                self.advance(_TENSOR_SHARE * 100 + share * int(m[1]), 100 * 100)
            else:
                self.advance(int(m[1]), 100)
        elif self._tensors and _CONVERTED.match(line):
            self._converted += 1
            seen = min(self._converted, self._tensors)  # header and lines can differ
            self.advance(seen * _TENSOR_SHARE, self._tensors * 100)
        elif m := _TENSOR.match(line):
            self.advance(int(m[1]), int(m[2]))
        elif m := _CHUNKS.search(line):
            self._chunks = int(m[1])
        elif self._chunks and (done := _CHUNK_DONE.findall(line)):
            self.advance(int(done[-1]), self._chunks)


def _count_tensors(source: Path) -> int:
    """Tensors listed in the safetensors headers of `source`; 0 when unknown."""
    files = sorted(source.glob("*.safetensors"))
    try:
        return sum(_header_tensors(f) for f in files)
    except (OSError, ValueError):  # not safetensors, truncated or bad JSON
        return 0


def _header_tensors(path: Path) -> int:
    with path.open("rb") as f:
        size = int.from_bytes(f.read(8), "little")
        if not 0 < size <= _MAX_HEADER:
            raise ValueError("bad safetensors header size")
        raw = f.read(size)
    if len(raw) != size:
        raise ValueError("truncated safetensors header")
    header = json.loads(raw)
    if not isinstance(header, dict):
        raise ValueError("safetensors header is not an object")
    return len(header.keys() - {"__metadata__"})


def _remove(path: Path) -> None:
    with contextlib.suppress(OSError):  # a Windows-locked file must not hide the error
        path.unlink(missing_ok=True)


def _find(root: Path, name: str) -> Path | None:
    for folder in (root, root / "build" / "bin"):
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return None


def build_gguf_plugin(
    tools_dir: Path | None,
    work_dir: Path,
    resolve_source: Callable[[str], Path],
    resolve_dataset: Callable[[str], Path],
    python: str | None = None,
    cache: ImatrixCache | None = None,
) -> GgufQuantizer | None:
    """The plugin when every llama.cpp tool is in `tools_dir`, else None.

    `python` runs the converter: a venv with the llama.cpp requirements (it keeps
    torch out of the backend); default is the backend's own Python.
    """
    if tools_dir is None:
        return None
    exe = ".exe" if sys.platform == "win32" else ""
    convert = _find(tools_dir, "convert_hf_to_gguf.py")
    quantize = _find(tools_dir, f"llama-quantize{exe}")
    imatrix = _find(tools_dir, f"llama-imatrix{exe}")
    if convert is None or quantize is None or imatrix is None:
        return None
    tools = LlamaCppTools(python or sys.executable, convert, quantize, imatrix)
    return GgufQuantizer(
        tools, run_command, work_dir, resolve_source, resolve_dataset, cache
    )
