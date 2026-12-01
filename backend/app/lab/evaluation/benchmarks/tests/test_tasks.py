"""P3.5a: the benchmark allowlist (multiple choice only; code execution blocked)."""

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.tasks import check_tasks, leaf_tasks


@pytest.mark.parametrize(
    "names",
    [
        ["hellaswag"],
        ["arc_easy", "arc_challenge"],
        ["mmlu"],
        ["mmlu_stem"],
        ["mmlu_anatomy"],
    ],
)
def test_check_tasks_given_allowed_names_accepts_them(names: list[str]) -> None:
    check_tasks(names)


@pytest.mark.parametrize("name", ["humaneval", "humaneval_plus", "mbpp", "cruxeval_o"])
def test_check_tasks_given_a_code_executing_task_raises_blocked(name: str) -> None:
    with pytest.raises(DomainError) as error:
        check_tasks(["hellaswag", name])
    assert error.value.code == "benchmark_blocked"
    assert "D3" in error.value.message


@pytest.mark.parametrize("names", [["nope"], ["gsm8k"], ["arc_challenge_chat"], []])
def test_check_tasks_given_an_unknown_name_raises_unknown(names: list[str]) -> None:
    with pytest.raises(DomainError) as error:
        check_tasks(names)
    assert error.value.code == "benchmark_unknown"


def test_leaf_tasks_given_a_task_is_the_task_itself() -> None:
    assert leaf_tasks("arc_easy") == ["arc_easy"]


def test_leaf_tasks_given_mmlu_are_its_57_subjects() -> None:
    leaves = leaf_tasks("mmlu")
    assert len(leaves) == 57
    assert "mmlu_anatomy" in leaves and "mmlu_stem" not in leaves


def test_leaf_tasks_given_an_mmlu_category_are_only_its_subjects() -> None:
    stem = leaf_tasks("mmlu_stem")
    assert "mmlu_abstract_algebra" in stem and "mmlu_world_religions" not in stem
    assert set(stem) < set(leaf_tasks("mmlu"))
