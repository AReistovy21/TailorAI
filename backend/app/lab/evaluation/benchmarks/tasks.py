"""The one allowlist of benchmarks: multiple choice tasks scored by log-likelihood."""

from functools import cache
from pathlib import Path

import lm_eval.tasks  # type: ignore[import-untyped]  # lm-eval ships no type hints
from lm_eval.tasks import TaskManager
from lm_eval.tasks._index import Kind  # type: ignore[import-untyped]  # lm-eval ships no type hints

from app.core.errors import DomainError

# Only these lm-eval folders are indexed, so no other task can even be loaded.
_FOLDERS = ("hellaswag", "arc", "mmlu/default")
_ALLOWED_TASKS = frozenset({"hellaswag", "arc_easy", "arc_challenge"})
# Tasks that run model-written code; they wait for the sandbox of decision D3 (P8).
_CODE_PREFIXES = ("humaneval", "mbpp", "cruxeval", "pseudo_to_code", "ds1000")


@cache
def benchmark_task_manager() -> TaskManager:
    """An lm-eval task index over the allowed folders only."""
    root = Path(lm_eval.tasks.__file__).parent
    return TaskManager(
        include_path=[str(root / folder) for folder in _FOLDERS],
        include_defaults=False,
    )


def _allowed() -> frozenset[str]:
    names: list[str] = benchmark_task_manager().all_tasks
    return _ALLOWED_TASKS | {n for n in names if n.startswith("mmlu")}


def check_tasks(names: list[str]) -> None:
    """Raise unless every name is an allowed benchmark."""
    if not names:
        raise DomainError("benchmark_unknown", "Choose at least one benchmark.")
    for name in names:
        if name.startswith(_CODE_PREFIXES):
            raise DomainError(
                "benchmark_blocked",
                f"{name} runs model-written code; it waits for the sandbox (D3, P8).",
            )
        if name not in _allowed():
            raise DomainError("benchmark_unknown", f"Unknown benchmark: {name}.")


def leaf_tasks(name: str) -> list[str]:
    """The tasks with a dataset under `name`: itself, or its group or tag members."""
    entry = benchmark_task_manager().task_index[name]
    if entry.kind == Kind.GROUP:
        members = entry.cfg["task"]
        members = [members] if isinstance(members, str) else members
    elif entry.kind == Kind.TAG:
        members = sorted(entry.tags)
    else:
        return [name]
    return [leaf for member in members for leaf in leaf_tasks(member)]
