"""P3.5b-4: what a judge reached through an API changes in the records.

No weights to hash: the model id and the version the API declares stand in. And the
user is told what the run costs and where the text goes before it starts.
"""

import math
from typing import Any

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.judge.cost import ApiCost, estimate_api_cost
from app.lab.evaluation.judge.outputs import config_hash
from app.lab.evaluation.judge.pairs import MAX_TOKENS, JudgeTask
from app.lab.evaluation.judge.rubric import SYSTEM_PROMPT, build_prompt

TASKS = [
    JudgeTask("a", "Q one?", "R one.", "orig one", "quant one"),
    JudgeTask("b", "Q two?", "R two.", "orig two answer", "quant two"),
]

# The identity of the judge


def test_an_api_judge_is_identified_by_its_model_and_declared_version() -> None:
    base: dict[str, Any] = {
        "judge_model_id": "gpt-x",
        "judge_weights_sha256": None,
        "judge_declared_version": "gpt-x-2026-11-01",
        "baseline_ref": "b",
    }
    one = config_hash(**base)
    assert len(one) == 64 and one == config_hash(**base)
    assert config_hash(**{**base, "judge_declared_version": "gpt-x-2026-12-01"}) != one
    assert config_hash(**{**base, "judge_model_id": "gpt-y"}) != one


def test_a_judge_without_weights_and_without_a_declared_version_is_refused() -> None:
    with pytest.raises(DomainError) as error:
        config_hash(judge_model_id="gpt-x", judge_weights_sha256=None, baseline_ref="b")
    assert error.value.code == "judge_identity_missing"


def test_a_local_judge_still_hashes_by_its_weights() -> None:
    one = config_hash(
        judge_model_id="m", judge_weights_sha256="a" * 64, baseline_ref="b"
    )
    other = config_hash(
        judge_model_id="m", judge_weights_sha256="c" * 64, baseline_ref="b"
    )
    assert one != other


def test_the_declared_version_changes_the_hash_of_a_local_judge_too() -> None:
    plain = config_hash(
        judge_model_id="m", judge_weights_sha256="a" * 64, baseline_ref="b"
    )
    versioned = config_hash(
        judge_model_id="m",
        judge_weights_sha256="a" * 64,
        judge_declared_version="v2",
        baseline_ref="b",
    )
    assert plain != versioned


# The cost the user is told about


def test_the_cost_is_two_calls_per_task_with_a_token_estimate_and_no_price() -> None:
    cost = estimate_api_cost(TASKS)

    assert isinstance(cost, ApiCost)
    assert cost.calls == 4
    assert cost.max_output_tokens == 4 * MAX_TOKENS
    expected_input = sum(
        math.ceil((len(SYSTEM_PROMPT) + len(build_prompt(t, first, second))) / 4)
        for t in TASKS
        for first, second in (
            (t.original_answer, t.quantized_answer),
            (t.quantized_answer, t.original_answer),
        )
    )
    assert cost.estimated_input_tokens == expected_input
    assert not hasattr(cost, "price")  # D9: no prices, the provider knows them


def test_the_run_is_announced_as_leaving_the_machine_and_costing_money() -> None:
    assert estimate_api_cost(TASKS).notices == (
        "task_text_leaves_machine",
        "paid_calls",
    )


def test_no_tasks_is_refused() -> None:
    with pytest.raises(DomainError) as error:
        estimate_api_cost([])
    assert error.value.code == "no_tasks"
