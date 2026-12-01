"""P3.5a: the preparation job that downloads the datasets of the allowed tasks.

The Hub boundary (`fetch`, which lets lm-eval load one task's dataset) is replaced
in the default run; the real download runs only with TAILOR_NETWORK_TESTS=1.
"""

import os
from pathlib import Path

import datasets  # type: ignore[import-untyped]  # datasets ships no py.typed
import pytest

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.prepare import prepare_benchmark_data
from app.lab.evaluation.benchmarks.runner import run_benchmarks
from app.lab.evaluation.sources.tests.test_transformers_source import _save_tiny_llama
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource


class _Job:
    def __init__(self, cancel_after: int | None = None) -> None:
        self.lines: list[str] = []
        self._cancel_after = cancel_after
        self._checks = 0

    def log(self, line: str) -> None:
        self.lines.append(line)

    def is_cancelled(self) -> bool:
        self._checks += 1
        return self._cancel_after is not None and self._checks > self._cancel_after


class _Fetch:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.caches: list[Path] = []
        self.offline: list[bool] = []

    def __call__(self, task_name: str) -> None:
        self.calls.append(task_name)
        self.caches.append(Path(datasets.config.HF_DATASETS_CACHE))
        self.offline.append(bool(datasets.config.HF_HUB_OFFLINE))


def test_prepare_given_tasks_fetches_each_leaf_online_inside_the_folder(
    tmp_path: Path,
) -> None:
    fetch, job = _Fetch(), _Job()
    prepare_benchmark_data(["arc_easy", "hellaswag"], tmp_path, job, fetch=fetch)
    assert fetch.calls == ["arc_easy", "hellaswag"]
    assert fetch.offline == [False, False]
    root = (tmp_path / "benchmarks").resolve()
    assert all(c.resolve().is_relative_to(root) for c in fetch.caches)
    assert any("arc_easy" in line for line in job.lines)
    assert any("hellaswag" in line for line in job.lines)


def test_prepare_given_mmlu_fetches_its_subjects_one_by_one(tmp_path: Path) -> None:
    fetch = _Fetch()
    prepare_benchmark_data(["mmlu"], tmp_path, _Job(), fetch=fetch)
    assert len(fetch.calls) == 57
    assert "mmlu_anatomy" in fetch.calls


def test_prepare_given_cancel_stops_before_the_next_task(tmp_path: Path) -> None:
    fetch = _Fetch()
    with pytest.raises(DomainError) as error:
        prepare_benchmark_data(
            ["arc_easy", "arc_challenge", "hellaswag"],
            tmp_path,
            _Job(cancel_after=1),
            fetch=fetch,
        )
    assert error.value.code == "benchmark_prepare_cancelled"
    assert fetch.calls == ["arc_easy"]


@pytest.mark.parametrize(
    ("names", "code"),
    [(["humaneval"], "benchmark_blocked"), (["x"], "benchmark_unknown")],
)
def test_prepare_given_a_task_outside_the_allowlist_fetches_nothing(
    tmp_path: Path, names: list[str], code: str
) -> None:
    fetch = _Fetch()
    with pytest.raises(DomainError) as error:
        prepare_benchmark_data(["arc_easy", *names], tmp_path, _Job(), fetch=fetch)
    assert error.value.code == code
    assert fetch.calls == []


@pytest.mark.skipif(
    os.environ.get("TAILOR_NETWORK_TESTS") != "1",
    reason="downloads arc_easy from the Hugging Face Hub; set TAILOR_NETWORK_TESTS=1",
)
def test_prepare_then_run_given_the_real_hub_evaluates_offline(tmp_path: Path) -> None:
    job = _Job()
    prepare_benchmark_data(["arc_easy"], tmp_path, job)
    assert any((tmp_path / "benchmarks").rglob("*.arrow"))
    source = TransformersLogitsSource(_save_tiny_llama(tmp_path / "llama", 3), "cpu")
    try:
        run = run_benchmarks(source, ["arc_easy"], 3, tmp_path)
    finally:
        source.close()
    [task] = [t for t in run.tasks if t.name == "arc_easy"]
    assert task.examples == 3
