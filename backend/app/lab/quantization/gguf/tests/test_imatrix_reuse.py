"""P2.6b: the GGUF plugin computes an imatrix once and reuses it for other formats."""

# ruff: noqa: F811  # the `source` fixture is imported, then used as a parameter

import hashlib
import shutil
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

from app.core.jobs.runner import JobContext
from app.lab.quantization.gguf.plugin import GgufQuantizer
from app.lab.quantization.gguf.tests.test_plugin import (  # noqa: F401  # fixtures
    TOOLS,
    FakeRunner,
    recipe,
    source,
)
from app.lab.quantization.imatrix import ImatrixKey, source_fingerprint


class MemoryCache:
    """An in-memory `ImatrixCache`; keeps its copies in its own folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.store: dict[ImatrixKey, Path] = {}
        self.gets: list[ImatrixKey] = []
        self.puts: list[ImatrixKey] = []

    def get(self, key: ImatrixKey) -> Path | None:
        self.gets.append(key)
        return self.store.get(key)

    def put(self, key: ImatrixKey, path: Path) -> None:
        self.puts.append(key)
        copy = self.folder / uuid.uuid4().hex
        shutil.copyfile(path, copy)
        self.store.setdefault(key, copy)


class RecordingJob:
    def __init__(self) -> None:
        self.job_id = uuid.uuid4()
        self.lines: list[str] = []
        self.messages: list[str] = []

    def log(self, line: str) -> None:
        self.lines.append(line)

    def is_cancelled(self) -> bool:
        return False

    def set_progress(self, percent: int, message: str | None = None) -> None:
        if message:
            self.messages.append(message)


def build(
    tmp_path: Path, source: Path, runner: FakeRunner, cache: MemoryCache
) -> GgufQuantizer:
    return GgufQuantizer(
        TOOLS,
        runner,
        tmp_path / "work",
        resolve_source=lambda model: source,
        resolve_dataset=lambda name: source / "calibration.txt",
        cache=cache,
    )


def execute(
    p: GgufQuantizer, fmt: str, job: RecordingJob | None = None
) -> RecordingJob:
    job = job or RecordingJob()
    p.execute(recipe(fmt, dataset="calibration"), cast(JobContext, job))
    return job


def imatrix_runs(runner: FakeRunner) -> int:
    return sum(1 for call in runner.calls if Path(call[0]).name == "llama-imatrix")


def quantize_calls(runner: FakeRunner) -> list[list[str]]:
    return [c for c in runner.calls if Path(c[0]).name == "llama-quantize"]


def test_execute_given_a_dataset_stores_the_imatrix_under_a_key_of_its_inputs(
    tmp_path: Path, source: Path
) -> None:
    cache = MemoryCache(tmp_path / "cache")
    execute(build(tmp_path, source, FakeRunner(), cache), "Q4_K_M")
    assert cache.puts == [
        ImatrixKey(
            "org/m",
            hashlib.sha256((source / "calibration.txt").read_bytes()).hexdigest(),
            source_fingerprint(source),
        )
    ]


def test_execute_given_the_same_model_and_dataset_reuses_the_imatrix_for_a_new_format(
    tmp_path: Path, source: Path
) -> None:
    runner, cache = FakeRunner(), MemoryCache(tmp_path / "cache")
    p = build(tmp_path, source, runner, cache)
    execute(p, "Q4_K_M")
    execute(p, "IQ4_XS")
    assert imatrix_runs(runner) == 1  # computed once, for the first format
    (cached,) = cache.store.values()
    second = quantize_calls(runner)[1]
    assert second[second.index("--imatrix") + 1] == str(cached)
    assert cached.exists()  # the plugin must not delete a file it did not create


def test_execute_given_a_reused_imatrix_says_so_in_the_log_and_the_progress_message(
    tmp_path: Path, source: Path
) -> None:
    p = build(tmp_path, source, FakeRunner(), MemoryCache(tmp_path / "cache"))
    execute(p, "Q4_K_M")
    job = execute(p, "IQ4_XS")
    assert any("cached" in line.lower() for line in job.lines)
    assert any("cached" in message.lower() for message in job.messages)
    assert not any(m.startswith("Calibrating") for m in job.messages)


def test_execute_given_a_changed_dataset_computes_a_new_imatrix(
    tmp_path: Path, source: Path
) -> None:
    runner, cache = FakeRunner(), MemoryCache(tmp_path / "cache")
    p = build(tmp_path, source, runner, cache)
    execute(p, "Q4_K_M")
    (source / "calibration.txt").write_text("different calibration text")
    execute(p, "IQ4_XS")
    assert imatrix_runs(runner) == 2 and len(cache.store) == 2


def test_execute_given_changed_weights_computes_a_new_imatrix(
    tmp_path: Path, source: Path
) -> None:
    runner, cache = FakeRunner(), MemoryCache(tmp_path / "cache")
    p = build(tmp_path, source, runner, cache)
    execute(p, "Q4_K_M")
    (source / "model.safetensors").write_bytes(bytes(3200))  # re-downloaded, other size
    execute(p, "IQ4_XS")
    assert imatrix_runs(runner) == 2


def test_execute_given_no_dataset_never_touches_the_cache(
    tmp_path: Path, source: Path
) -> None:
    cache = MemoryCache(tmp_path / "cache")
    p = build(tmp_path, source, FakeRunner(), cache)
    p.execute(recipe("Q4_K_M"), cast(JobContext, RecordingJob()))
    assert cache.gets == [] and cache.puts == []


def test_execute_given_a_failing_imatrix_stores_nothing(
    tmp_path: Path, source: Path
) -> None:
    cache = MemoryCache(tmp_path / "cache")
    p = build(tmp_path, source, FakeRunner(fail_on="llama-imatrix"), cache)
    try:
        execute(p, "Q4_K_M")
    except Exception:  # noqa: BLE001  # the failure itself is covered by test_plugin
        pass
    assert cache.puts == [] and cache.store == {}


def test_execute_given_a_failing_quantize_keeps_the_cached_imatrix(
    tmp_path: Path, source: Path
) -> None:
    cache = MemoryCache(tmp_path / "cache")
    execute(build(tmp_path, source, FakeRunner(), cache), "Q4_K_M")
    (cached,) = cache.store.values()
    failing = build(tmp_path, source, FakeRunner(fail_on="llama-quantize"), cache)
    try:
        execute(failing, "IQ4_XS")
    except Exception:  # noqa: BLE001
        pass
    assert cached.exists()


# --- review fixes ------------------------------------------------------------


class BrokenCache(MemoryCache):
    def __init__(self, folder: Path, broken: str) -> None:
        super().__init__(folder)
        self.broken = broken

    def get(self, key: ImatrixKey) -> Path | None:
        if self.broken == "get":
            raise OSError("cache down")
        return super().get(key)

    def put(self, key: ImatrixKey, path: Path) -> None:
        if self.broken == "put":
            raise OSError("cache down")
        super().put(key, path)


def test_execute_given_a_cache_whose_get_fails_computes_and_quantizes(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p = build(tmp_path, source, runner, BrokenCache(tmp_path / "cache", "get"))
    out = p.execute(recipe("Q4_K_M", dataset="d"), cast(JobContext, RecordingJob()))
    assert imatrix_runs(runner) == 1 and p.verify(out)


def test_execute_given_a_cache_whose_put_fails_logs_it_and_quantizes(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p = build(tmp_path, source, runner, BrokenCache(tmp_path / "cache", "put"))
    job = execute(p, "Q4_K_M")
    assert "Could not store the importance matrix in the cache" in job.lines
    quantize = quantize_calls(runner)[0]
    (imatrix,) = [c for c in runner.calls if Path(c[0]).name == "llama-imatrix"]
    assert quantize[quantize.index("--imatrix") + 1] == imatrix[imatrix.index("-o") + 1]


def test_execute_given_a_dataset_runs_imatrix_on_a_hashed_copy_in_the_work_dir(
    tmp_path: Path, source: Path
) -> None:
    seen: dict[str, bytes] = {}
    runner = FakeRunner()

    def recording(
        argv: Sequence[str],
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
    ) -> int:
        if Path(argv[0]).name == "llama-imatrix":
            given = Path(argv[list(argv).index("-f") + 1])
            seen[str(given)] = given.read_bytes()
        return runner(argv, log, is_cancelled)

    cache = MemoryCache(tmp_path / "cache")
    p = GgufQuantizer(
        TOOLS,
        recording,
        tmp_path / "work",
        resolve_source=lambda model: source,
        resolve_dataset=lambda name: source / "calibration.txt",
        cache=cache,
    )
    execute(p, "Q4_K_M")
    ((path, content),) = seen.items()
    copy = Path(path)
    assert copy.parent == tmp_path / "work" and copy.name.endswith(".dataset.txt")
    assert hashlib.sha256(content).hexdigest() == cache.puts[0].dataset_hash
    assert not copy.exists()  # removed in `finally`
