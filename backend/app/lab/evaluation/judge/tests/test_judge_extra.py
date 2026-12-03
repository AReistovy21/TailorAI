"""P3.5b-2: cases the lead's tests leave out (nonce loop, request size, edges)."""

from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

import pytest

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.evaluation.judge import outputs, pairs, rubric
from app.lab.evaluation.judge.outputs import config_hash, tasks_hash, to_records
from app.lab.evaluation.judge.pairs import MAX_TOKENS, JudgeTask, Judgment, judge_pairs
from app.lab.evaluation.judge.summary import summarize

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
TASK = JudgeTask("t1", "Q?", "R.", "orig", "quant")


class ScriptedEngine:
    def __init__(self, replies: list[str | Exception]) -> None:
        self.replies = list(replies)
        self.requests: list[GenerationRequest] = []

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield TokenEvent(reply)

    def close(self) -> None:
        raise AssertionError("the judge must not close the engine")


def ok(one: int, two: int) -> str:
    return f'{{"response_1": {one}, "response_2": {two}}}'


def judged(
    task_id: str, order: str, original: int | None, quantized: int | None
) -> Judgment:
    return Judgment(task_id, order, "r", original, quantized)  # type: ignore[arg-type]  # test helper


# The prompt


def test_the_nonce_is_hashed_again_when_the_content_holds_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []
    real = rubric._hash16

    def first_is_taken(text: str) -> str:
        seen.append(text)
        return "deadbeefdeadbeef" if len(seen) == 1 else real(text)

    monkeypatch.setattr(rubric, "_hash16", first_is_taken)

    text = rubric.build_prompt(TASK, "says deadbeefdeadbeef", "b")

    assert len(seen) >= 2
    assert "<<<DATA deadbeefdeadbeef>>>" not in text
    opener = next(line for line in text.splitlines() if line.startswith("<<<DATA "))
    assert (
        opener.removeprefix("<<<DATA ").removesuffix(">>>")
        not in "says deadbeefdeadbeef"
    )


def test_the_prompt_hash_changes_with_the_system_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = rubric.prompt_hash()
    monkeypatch.setattr(rubric, "SYSTEM_PROMPT", rubric.SYSTEM_PROMPT + " ")
    assert rubric.prompt_hash() != before


def test_the_prompt_hash_changes_with_the_rubric_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = rubric.prompt_hash()
    monkeypatch.setattr(rubric, "RUBRIC_VERSION", rubric.RUBRIC_VERSION + "x")
    assert rubric.prompt_hash() != before


@pytest.mark.parametrize(
    "text",
    [
        '{"response_1": 3, "response_1": 4, "response_2": 2}',
        '{"response_1": -1, "response_2": 3}',
        '{"response_1": null, "response_2": 3}',
        "{}",
        "3",
    ],
)
def test_parse_reply_refuses_more_odd_shapes(text: str) -> None:
    with pytest.raises(DomainError) as error:
        rubric.parse_reply(text)
    assert error.value.code == "judge_reply_invalid"


# Judging pairs


def test_every_request_asks_for_max_tokens() -> None:
    engine = ScriptedEngine([ok(3, 3), ok(3, 3)])
    judge_pairs(engine, [TASK])
    assert MAX_TOKENS == 256
    assert [r.max_tokens for r in engine.requests] == [MAX_TOKENS, MAX_TOKENS]


def test_a_domain_error_of_the_engine_passes_through() -> None:
    engine = ScriptedEngine([DomainError("engine_busy", "Busy.")])
    with pytest.raises(DomainError) as error:
        judge_pairs(engine, [TASK])
    assert error.value.code == "engine_busy"


def test_an_engine_failure_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    engine = ScriptedEngine([RuntimeError("boom")])
    with pytest.raises(DomainError):
        judge_pairs(engine, [TASK])
    assert any(r.name == pairs.__name__ for r in caplog.records)


# Summary


def test_a_task_with_no_valid_judgment_is_left_out() -> None:
    tasks = [JudgeTask(str(i), "Q", "R", "o", "q") for i in range(20)]
    judgments = [
        judged("0", "original_first", None, None),
        judged("0", "quantized_first", 3, 5),
    ]
    judgments += [judged("1", "original_first", None, None)]  # 2 of 3 invalid: too many
    with pytest.raises(DomainError):
        summarize(tasks, judgments)

    tasks = [JudgeTask(str(i), "Q", "R", "o", "q") for i in range(21)]
    judgments = [judged("0", "original_first", None, None)]
    judgments += [judged(t.task_id, "original_first", 3, 4) for t in tasks[1:]]
    summary = summarize(tasks, judgments)  # 1 of 21 invalid: under 5%
    assert summary.tasks == 20
    assert summary.winrate == 1.0


def test_two_ties_agree_and_one_valid_order_is_not_counted() -> None:
    tasks = [JudgeTask(t, "Q", "R", "o", "q") for t in ("a", "b")]
    judgments = [
        judged("a", "original_first", 3, 3),
        judged("a", "quantized_first", 4, 4),
        judged("b", "original_first", 2, 5),
    ]
    assert summarize(tasks, judgments).swap_agreement == 1.0


@pytest.mark.parametrize("seed", range(20))
def test_bootstrap_intervals_always_make_valid_records(seed: int) -> None:
    import random

    rng = random.Random(seed)
    tasks = [
        JudgeTask(str(i), "Q", "R", "o" * 3, "q" * 2) for i in range(rng.randint(1, 15))
    ]
    judgments = [
        judged(t.task_id, order, rng.randint(1, 5), rng.randint(1, 5))
        for t in tasks
        for order in ("original_first", "quantized_first")
    ]
    summary = summarize(tasks, judgments, seed=seed, resamples=200)

    records = to_records(
        summary,
        model_id="m",
        quantization="q",
        dataset="d",
        config_hash="a" * 64,
        env_hash="b" * 64,
        catalog_hash=tasks_hash(tasks),
        recorded_at=NOW,
    )

    assert records[0].ci_low is not None and records[0].ci_high is not None
    assert records[0].ci_low <= records[0].value <= records[0].ci_high


# Hashes


def test_the_tasks_hash_sees_where_one_field_ends() -> None:
    one = JudgeTask("a", "ab", "c", "o", "q")
    two = JudgeTask("a", "a", "bc", "o", "q")
    assert tasks_hash([one]) != tasks_hash([two])


def test_the_config_hash_follows_the_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    args: dict[str, Any] = {
        "judge_model_id": "j",
        "judge_weights_sha256": "a" * 64,
        "baseline_ref": "b",
    }
    before = config_hash(**args)
    monkeypatch.setattr(outputs, "prompt_hash", lambda: "0" * 64)
    assert config_hash(**args) != before


# Review answers (lead, P3.5b-2)


def test_empty_original_answers_give_no_length_ratio_and_no_record() -> None:
    tasks = [JudgeTask("a", "Q", "R", "", "q"), JudgeTask("b", "Q", "R", "", "")]
    judgments = [judged(t.task_id, "original_first", 3, 4) for t in tasks]

    summary = summarize(tasks, judgments)

    assert summary.length_ratio is None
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
    assert "judge_length_ratio" not in [r.kpi_id for r in records]


def test_a_judgment_of_an_unknown_task_is_refused_first() -> None:
    tasks = [JudgeTask("a", "Q", "R", "o", "q")]
    # Also all invalid: the unknown task must be reported before that.
    judgments = [judged("a", "original_first", None, None)]
    judgments += [judged("zz", "original_first", None, None)]
    with pytest.raises(DomainError) as error:
        summarize(tasks, judgments)
    assert error.value.code == "judgment_unknown_task"
