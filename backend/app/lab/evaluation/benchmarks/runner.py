"""Run the allowed lm-eval benchmarks on a logits source, offline."""

from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import lm_eval  # type: ignore[import-untyped]  # lm-eval ships no type hints
from lm_eval.tasks import TaskManager  # type: ignore[import-untyped]  # lm-eval ships no type hints

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.hf_env import hf_datasets
from app.lab.evaluation.benchmarks.lm import LogitsSourceLM, TextLogitsSource
from app.lab.evaluation.benchmarks.tasks import benchmark_task_manager, check_tasks

SEED = 1234
FEWSHOT = 0  # passed to lm-eval, so the run does not depend on the task default


@dataclass(frozen=True)
class TaskResult:
    """One task or group: accuracy, its standard error and how many examples."""

    name: str
    acc: float
    acc_stderr: float | None
    acc_norm: float | None
    acc_norm_stderr: float | None
    examples: int
    version: str
    dataset_ref: str | None = None  # path and name of the dataset in the task
    dataset_revision: str | None = None  # None: lm-eval gave no revision


@dataclass(frozen=True)
class BenchmarkRun:
    lm_eval_version: str
    tasks: tuple[TaskResult, ...]


def run_benchmarks(
    source: TextLogitsSource,
    tasks: list[str],
    limit: int | None,
    data_dir: Path,
    *,
    task_manager: TaskManager | None = None,
) -> BenchmarkRun:
    """Evaluate `source` on `tasks` with the datasets prepared under `data_dir`."""
    check_tasks(tasks)
    with hf_datasets(data_dir, offline=True):
        try:
            output = lm_eval.simple_evaluate(
                model=LogitsSourceLM(source),
                tasks=tasks,
                limit=limit,
                num_fewshot=FEWSHOT,
                batch_size=1,
                task_manager=task_manager or benchmark_task_manager(),
                log_samples=False,
                random_seed=SEED,
                numpy_random_seed=SEED,
                torch_random_seed=SEED,
                fewshot_random_seed=SEED,
            )
        except ConnectionError as error:  # what datasets raises offline without a cache
            raise DomainError(
                "benchmark_data_missing",
                "The benchmark data is not on this machine; run the preparation first.",
            ) from error
    return BenchmarkRun(version("lm_eval"), _task_results(output))


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) else None  # groups give "N/A"


def _examples(name: str, output: dict[str, dict[str, object]]) -> int:
    counts = output["n-samples"].get(name)
    if isinstance(counts, dict):
        return int(counts["effective"])
    children = output.get("group_subtasks", {}).get(name)
    assert isinstance(children, list)
    return sum(_examples(str(child), output) for child in children)


def _dataset(
    name: str, output: dict[str, dict[str, object]]
) -> tuple[str | None, str | None]:
    """What the task config says of its dataset; a group has no config of its own."""
    config = output.get("configs", {}).get(name)
    if not isinstance(config, dict) or not config.get("dataset_path"):
        return None, None
    ref = f"{config['dataset_path']}/{config.get('dataset_name') or ''}"
    kwargs = config.get("dataset_kwargs")
    revision = kwargs.get("revision") if isinstance(kwargs, dict) else None
    return ref, str(revision) if revision else None


def _task_results(output: dict[str, dict[str, object]]) -> tuple[TaskResult, ...]:
    results: list[TaskResult] = []
    for name, metrics in output["results"].items():
        assert isinstance(metrics, dict)
        ref, revision = _dataset(name, output)
        results.append(
            TaskResult(
                name=name,
                acc=float(metrics["acc,none"]),
                acc_stderr=_number(metrics.get("acc_stderr,none")),
                acc_norm=_number(metrics.get("acc_norm,none")),
                acc_norm_stderr=_number(metrics.get("acc_norm_stderr,none")),
                examples=_examples(name, output),
                version=str(output["versions"][name]),
                dataset_ref=ref,
                dataset_revision=revision,
            )
        )
    return tuple(results)
