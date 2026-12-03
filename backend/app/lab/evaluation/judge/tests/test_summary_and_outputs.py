"""P3.5b-2: from judgments to numbers, a log file and measure records."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.judge.outputs import (
    config_hash,
    tasks_hash,
    to_records,
    write_log,
)
from app.lab.evaluation.judge.pairs import JudgeTask, Judgment
from app.lab.evaluation.judge.summary import MAX_INVALID_RATE, summarize

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def task(task_id: str, original: str = "aaaa", quantized: str = "bb") -> JudgeTask:
    return JudgeTask(task_id, "Q?", "R.", original, quantized)


def judged(
    task_id: str, order: str, original: int | None, quantized: int | None
) -> Judgment:
    return Judgment(task_id, order, "reply" if original else "bad", original, quantized)  # type: ignore[arg-type]  # test helper


def both(task_id: str, original: int, quantized: int) -> list[Judgment]:
    """The same verdict in both orders."""
    return [
        judged(task_id, "original_first", original, quantized),
        judged(task_id, "quantized_first", original, quantized),
    ]


# Summary


def test_the_candidate_wins_when_its_score_is_higher_in_both_orders() -> None:
    tasks = [task("a"), task("b")]
    judgments = both("a", 3, 5) + both("b", 4, 4)  # a: +2 win, b: 0 tie

    summary = summarize(tasks, judgments)

    assert summary.tasks == 2
    assert summary.winrate == pytest.approx(0.75)  # a counts 1, the tie counts 0.5
    assert summary.score_delta == pytest.approx(1.0)  # mean of +2 and 0


def test_a_loss_counts_zero_and_a_negative_delta() -> None:
    summary = summarize([task("a")], both("a", 5, 2))
    assert summary.winrate == 0.0
    assert summary.score_delta == pytest.approx(-3.0)


def test_a_task_delta_averages_its_two_orders() -> None:
    judgments = [
        judged("a", "original_first", 4, 5),  # +1
        judged("a", "quantized_first", 4, 2),  # -2
    ]
    summary = summarize([task("a")], judgments)
    assert summary.score_delta == pytest.approx(-0.5)
    assert summary.winrate == 0.0


def test_swap_agreement_is_the_share_of_tasks_with_the_same_sign_in_both_orders() -> (
    None
):
    judgments = (
        both("a", 3, 5)  # agree
        + [
            judged("b", "original_first", 3, 5),  # candidate better
            judged("b", "quantized_first", 5, 3),  # candidate worse: the judge flipped
        ]
    )
    summary = summarize([task("a"), task("b")], judgments)
    assert summary.swap_agreement == pytest.approx(0.5)


def test_the_invalid_rate_counts_judgments_and_may_not_pass_the_limit() -> None:
    assert MAX_INVALID_RATE == 0.05
    tasks = [task(str(i)) for i in range(10)]  # 20 judgments
    ok = [j for t in tasks for j in both(t.task_id, 3, 4)]
    one_bad = [judged("0", "original_first", None, None), *ok[1:]]  # 1 of 20 = 5%

    summary = summarize(tasks, one_bad)

    assert summary.invalid_rate == pytest.approx(0.05)
    two_bad = [
        judged("0", "original_first", None, None),
        judged("1", "original_first", None, None),
        *ok[2:],
    ]
    with pytest.raises(DomainError) as error:
        summarize(tasks, two_bad)
    assert error.value.code == "judge_too_many_invalid"


def test_with_no_valid_judgment_at_all_it_raises() -> None:
    with pytest.raises(DomainError) as error:
        summarize([task("a")], [judged("a", "original_first", None, None)] * 2)
    assert error.value.code in {"judge_no_valid", "judge_too_many_invalid"}


def test_the_length_ratio_is_the_mean_quantized_over_the_mean_original_length() -> None:
    tasks = [task("a", "x" * 10, "x" * 5), task("b", "x" * 30, "x" * 5)]
    summary = summarize(tasks, both("a", 3, 3) + both("b", 3, 3))
    assert summary.length_ratio == pytest.approx(10 / 40)  # not the mean of 0.5, 1/6


def test_the_intervals_hold_the_value_and_a_seed_makes_them_repeatable() -> None:
    tasks = [task(str(i)) for i in range(30)]
    judgments = [j for i, t in enumerate(tasks) for j in both(t.task_id, 3, 3 + i % 3)]

    one = summarize(tasks, judgments, seed=7)
    two = summarize(tasks, judgments, seed=7)

    assert one == two
    low, high = one.score_delta_ci
    assert low <= one.score_delta <= high
    low, high = one.winrate_ci
    assert low <= one.winrate <= high


def test_identical_verdicts_give_a_zero_width_interval() -> None:
    tasks = [task(str(i)) for i in range(5)]
    judgments = [j for t in tasks for j in both(t.task_id, 3, 4)]
    summary = summarize(tasks, judgments)
    assert summary.score_delta_ci == (1.0, 1.0)
    assert summary.winrate_ci == (1.0, 1.0)


# The log file


def test_the_log_is_one_json_line_per_judgment_with_a_digest(tmp_path: Path) -> None:
    judgments = [*both("a", 3, 5), judged("b", "original_first", None, None)]
    path = tmp_path / "judgments.jsonl"

    digest = write_log(path, judgments)

    lines = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    assert lines[0] == {
        "taskId": "a",
        "order": "original_first",
        "reply": "reply",
        "originalScore": 3,
        "quantizedScore": 5,
    }
    assert lines[2]["originalScore"] is None
    assert digest.size_bytes == path.stat().st_size
    assert len(digest.sha256) == 64
    assert not list(tmp_path.glob("*.partial"))


def test_the_log_never_overwrites_a_file(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    path.write_text("keep", "utf-8")
    with pytest.raises(DomainError) as error:
        write_log(path, both("a", 3, 5))
    assert error.value.code == "log_exists"
    assert path.read_text("utf-8") == "keep"


def test_the_log_refuses_no_judgments(tmp_path: Path) -> None:
    with pytest.raises(DomainError) as error:
        write_log(tmp_path / "x.jsonl", [])
    assert error.value.code == "log_empty"
    assert not list(tmp_path.iterdir())


# Hashes


def test_the_config_hash_depends_on_the_judge_and_the_baseline() -> None:
    base: dict[str, Any] = {
        "judge_model_id": "j",
        "judge_weights_sha256": "a" * 64,
        "baseline_ref": "b",
    }
    reference = config_hash(**base)
    assert len(reference) == 64 and reference == config_hash(**base)
    for key, value in (
        ("judge_model_id", "other"),
        ("judge_weights_sha256", "c" * 64),
        ("baseline_ref", "other"),
    ):
        assert config_hash(**{**base, key: value}) != reference


def test_the_tasks_hash_ignores_order_and_sees_any_edit() -> None:
    a, b = task("a"), task("b")
    assert tasks_hash([a, b]) == tasks_hash([b, a])
    edited = JudgeTask("a", "Q?", "R.", "aaaa", "CHANGED")
    assert tasks_hash([edited, b]) != tasks_hash([a, b])
    assert len(tasks_hash([a, b])) == 64


# Records


def test_the_summary_becomes_measure_records_of_the_candidate() -> None:
    tasks = [task(str(i)) for i in range(20)]
    judgments = [j for i, t in enumerate(tasks) for j in both(t.task_id, 3, 3 + i % 3)]
    summary = summarize(tasks, judgments)

    records = to_records(
        summary,
        model_id="org/model",
        quantization="q4_k_m",
        dataset="my-tasks",
        config_hash="a" * 64,
        env_hash="b" * 64,
        catalog_hash=tasks_hash(tasks),
        recorded_at=NOW,
    )

    by_kpi = {r.kpi_id: r for r in records}
    assert list(by_kpi) == [
        "judge_winrate",
        "judge_score_delta",
        "judge_swap_agreement",
        "judge_invalid_rate",
        "judge_length_ratio",
    ]
    assert all(
        (r.model_id, r.quantization, r.dataset, r.source)
        == ("org/model", "q4_k_m", "my-tasks", "judge")
        for r in records
    )
    assert all(r.n == summary.tasks for r in records)
    winrate = by_kpi["judge_winrate"]
    assert winrate.value == summary.winrate and winrate.unit == "ratio"
    assert winrate.ci_low is not None and winrate.ci_high is not None
    assert by_kpi["judge_score_delta"].unit == "points"
    assert by_kpi["judge_swap_agreement"].ci_low is None
    assert by_kpi["judge_invalid_rate"].value == 0.0


def test_without_swap_agreement_that_record_is_left_out() -> None:
    tasks = [task(str(i)) for i in range(20)]
    judgments = [judged(t.task_id, "original_first", 3, 4) for t in tasks]
    summary = summarize(tasks, judgments)
    assert summary.swap_agreement is None

    records = to_records(
        summary,
        model_id="m",
        quantization="q",
        dataset="d",
        config_hash="a" * 64,
        env_hash="b" * 64,
        catalog_hash="c" * 64,
        recorded_at=NOW,
    )

    assert "judge_swap_agreement" not in [r.kpi_id for r in records]
