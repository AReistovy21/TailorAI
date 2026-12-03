"""P3.5b-4 review findings: identity hash edge cases and pinned literals."""

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.judge.cost import estimate_api_cost
from app.lab.evaluation.judge.outputs import config_hash
from app.lab.evaluation.judge.pairs import JudgeTask


@pytest.mark.parametrize("weights, version", [("", None), (None, ""), ("", "")])
def test_an_empty_identity_does_not_count(
    weights: str | None, version: str | None
) -> None:
    with pytest.raises(DomainError) as error:
        config_hash(
            judge_model_id="m",
            judge_weights_sha256=weights,
            judge_declared_version=version,
            baseline_ref="b",
        )
    assert error.value.code == "judge_identity_missing"


def test_the_hash_of_a_local_judge_is_pinned() -> None:
    # Same value as before the API judge existed: stored hashes stay valid.
    assert (
        config_hash(judge_model_id="m", judge_weights_sha256="a" * 64, baseline_ref="b")
        == "a4f751ac15bc616daf684c33b36adfebef5d86de7ef1f7c6bbf664b552c3ba13"
    )


def test_the_cost_of_one_tiny_task_is_pinned() -> None:
    cost = estimate_api_cost([JudgeTask("a", "Q?", "R", "x", "y")])
    assert (cost.calls, cost.estimated_input_tokens, cost.max_output_tokens) == (
        2,
        466,
        512,
    )
