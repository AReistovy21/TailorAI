"""P3.5a: `run_benchmarks` with lm-eval, offline, on the tiny Llama of P3.2b.

The local task is a 5-question copy of `arc_easy` (YAML + JSON in `tmp_path`), so the
whole lm-eval pipeline runs without network.
"""

import json
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path

import pytest
from lm_eval.tasks import TaskManager  # type: ignore[import-untyped]  # lm-eval ships no type hints

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.runner import run_benchmarks
from app.lab.evaluation.benchmarks.tests.fakes import CharSource
from app.lab.evaluation.sources.tests.test_transformers_source import _save_tiny_llama
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource

_DOCS = [
    {"query": "the cat", "choices": ["sat", "ran", "dog", "mat"], "label": 0},
    {"query": "the dog", "choices": ["ran", "sat", "cat", "on"], "label": 0},
    {"query": "a cat sat on", "choices": ["the", "ran", "dog", "a"], "label": 0},
    {"query": "the dog ran on a", "choices": ["mat", "sat", "the", "ran"], "label": 0},
    {"query": "a dog sat on the", "choices": ["mat", "cat", "on", "a"], "label": 1},
]

_YAML = """task: arc_easy
dataset_path: json
dataset_kwargs:
  data_files:
    test: {data}
output_type: multiple_choice
test_split: test
doc_to_text: "{{{{query}}}}"
doc_to_target: "{{{{label}}}}"
doc_to_choice: "choices"
metric_list:
  - metric: acc
    aggregation: mean
    higher_is_better: true
  - metric: acc_norm
    aggregation: mean
    higher_is_better: true
metadata:
  version: 3.0
"""


@pytest.fixture(scope="module")
def llama(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[TransformersLogitsSource]:
    folder = _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), seed=3)
    created = TransformersLogitsSource(folder, "cpu")
    yield created
    created.close()


@pytest.fixture
def local_tasks(tmp_path: Path) -> TaskManager:
    folder = tmp_path / "tasks"
    folder.mkdir()
    data = folder / "docs.jsonl"
    data.write_text("\n".join(json.dumps(d) for d in _DOCS), encoding="utf-8")
    (folder / "arc_easy.yaml").write_text(
        _YAML.format(data=data.as_posix()), encoding="utf-8"
    )
    return TaskManager(include_path=str(folder), include_defaults=False)


def test_run_benchmarks_given_a_local_task_scores_every_example(
    llama: TransformersLogitsSource, local_tasks: TaskManager, tmp_path: Path
) -> None:
    run = run_benchmarks(
        llama, ["arc_easy"], None, tmp_path / "data", task_manager=local_tasks
    )
    assert run.lm_eval_version == version("lm_eval")
    [task] = run.tasks
    assert task.name == "arc_easy"
    assert task.examples == 5
    assert task.version == "3.0"
    assert 0.0 <= task.acc <= 1.0
    assert task.acc * 5 == pytest.approx(round(task.acc * 5))
    assert task.acc_norm is not None and 0.0 <= task.acc_norm <= 1.0
    assert task.acc_stderr is not None and task.acc_stderr >= 0.0


def test_run_benchmarks_given_the_same_call_twice_gives_the_same_numbers(
    llama: TransformersLogitsSource, local_tasks: TaskManager, tmp_path: Path
) -> None:
    first = run_benchmarks(
        llama, ["arc_easy"], None, tmp_path / "data", task_manager=local_tasks
    )
    second = run_benchmarks(
        llama, ["arc_easy"], None, tmp_path / "data", task_manager=local_tasks
    )
    assert first == second


def test_run_benchmarks_given_a_limit_scores_only_that_many(
    llama: TransformersLogitsSource, local_tasks: TaskManager, tmp_path: Path
) -> None:
    run = run_benchmarks(
        llama, ["arc_easy"], 2, tmp_path / "data", task_manager=local_tasks
    )
    assert run.tasks[0].examples == 2


def test_run_benchmarks_writes_the_dataset_cache_inside_the_data_dir(
    llama: TransformersLogitsSource, local_tasks: TaskManager, tmp_path: Path
) -> None:
    run_benchmarks(llama, ["arc_easy"], 1, tmp_path / "data", task_manager=local_tasks)
    assert any((tmp_path / "data" / "benchmarks").rglob("*.arrow"))


def test_run_benchmarks_given_data_not_prepared_raises_data_missing(
    tmp_path: Path,
) -> None:
    # the real arc_easy task, offline, on an empty data dir: no network is tried
    with pytest.raises(DomainError) as error:
        run_benchmarks(CharSource(), ["arc_easy"], 2, tmp_path)
    assert error.value.code == "benchmark_data_missing"
    assert "prepar" in error.value.message.lower()


@pytest.mark.parametrize(
    ("name", "code"),
    [("humaneval", "benchmark_blocked"), ("nope", "benchmark_unknown")],
)
def test_run_benchmarks_given_a_task_outside_the_allowlist_raises(
    tmp_path: Path, name: str, code: str
) -> None:
    with pytest.raises(DomainError) as error:
        run_benchmarks(CharSource(), [name], 2, tmp_path)
    assert error.value.code == code


def test_run_benchmarks_given_a_group_counts_the_examples_of_its_tasks(
    llama: TransformersLogitsSource, local_tasks: TaskManager, tmp_path: Path
) -> None:
    group = tmp_path / "tasks" / "mmlu.yaml"
    group.write_text(
        "group: mmlu\ntask:\n  - arc_easy\naggregate_metric_list:\n"
        "  - metric: acc\n    weight_by_size: true\nmetadata:\n  version: 2\n",
        encoding="utf-8",
    )
    tasks = TaskManager(include_path=str(group.parent), include_defaults=False)
    run = run_benchmarks(llama, ["mmlu"], None, tmp_path / "data", task_manager=tasks)
    by_name = {task.name: task for task in run.tasks}
    assert by_name["mmlu"].examples == 5
    assert by_name["mmlu"].acc == pytest.approx(by_name["arc_easy"].acc)
