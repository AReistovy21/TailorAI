"""P3.5b-3a: a judge run that keeps its work when the engine fails.

The log is appended judgment by judgment, its path is generated under the data
directory, and the judge and the candidate of one family raise a warning.
"""

import json
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.artifacts.hashing import hash_artifact
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.evaluation.judge.outputs import (
    JudgmentLog,
    judge_log_path,
    judge_warnings,
)
from app.lab.evaluation.judge.pairs import JudgeTask, Judgment, judge_pairs
from app.lab.evaluation.judge.run import run_judge

OWNER = uuid.uuid4()


def task(task_id: str) -> JudgeTask:
    return JudgeTask(task_id, "Q?", "R.", "orig answer", "quant answer")


def judgment(task_id: str, order: str = "original_first") -> Judgment:
    return Judgment(task_id, order, "reply", 3, 4)  # type: ignore[arg-type]  # test helper


class FakeEngine:
    """Replays scripted replies; an exception in the script is raised."""

    def __init__(self, replies: list[str | Exception]) -> None:
        self.replies = list(replies)

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield TokenEvent(reply)

    def close(self) -> None:
        pass


OK = '{"response_1": 3, "response_2": 4}'


def lines(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


# The log, appended as the run goes


def test_the_log_gets_one_line_per_append_and_a_digest_at_the_end(
    tmp_path: Path,
) -> None:
    path = tmp_path / "judgments.jsonl"
    with JudgmentLog(path) as log:
        log.append(judgment("a"))
        log.append(judgment("a", "quantized_first"))
        digest = log.close()

    assert [row["taskId"] for row in lines(path)] == ["a", "a"]
    assert lines(path)[1]["order"] == "quantized_first"
    assert digest == hash_artifact(path)


def test_a_line_is_on_disk_as_soon_as_it_is_appended(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    with JudgmentLog(path) as log:
        log.append(judgment("a"))
        assert len(lines(path)) == 1  # flushed, not held in a buffer
        log.close()


def test_the_log_never_opens_an_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    path.write_text("keep", "utf-8")
    with pytest.raises(DomainError) as error:
        JudgmentLog(path)
    assert error.value.code == "log_exists"
    assert path.read_text("utf-8") == "keep"


def test_an_error_inside_the_block_keeps_the_lines_already_written(
    tmp_path: Path,
) -> None:
    path = tmp_path / "judgments.jsonl"
    with pytest.raises(RuntimeError):
        with JudgmentLog(path) as log:
            log.append(judgment("a"))
            raise RuntimeError("boom")
    assert [row["taskId"] for row in lines(path)] == ["a"]


def test_a_log_with_no_line_leaves_no_file(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    with pytest.raises(RuntimeError):
        with JudgmentLog(path):
            raise RuntimeError("boom")
    assert not path.exists()
    with pytest.raises(DomainError) as error:
        with JudgmentLog(path) as log:
            log.close()
    assert error.value.code == "log_empty"
    assert not path.exists()


def test_a_reply_with_odd_characters_is_written_as_valid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    with JudgmentLog(path) as log:
        log.append(Judgment("a", "original_first", "x\ud800y\u2028", None, None))
        log.close()
    path.read_bytes().decode("utf-8")  # does not raise


# The path of a run


def test_the_log_path_is_generated_under_the_data_dir(tmp_path: Path) -> None:
    one = judge_log_path(tmp_path, OWNER)
    two = judge_log_path(tmp_path, OWNER)

    assert one != two
    assert one.suffix == ".jsonl"
    assert one.parent == tmp_path / "judge" / str(OWNER)
    assert one.parent.is_dir()  # ready to be opened
    assert not one.exists()


# One family, one warning


@pytest.mark.parametrize(
    ("judge", "candidate", "same"),
    [
        ("Qwen/Qwen3-32B", "Qwen/Qwen3-0.6B", True),
        ("unsloth/Qwen3-32B-GGUF", "Qwen/Qwen3-0.6B", True),
        ("org/QWEN3-32B", "Qwen/qwen3-0.6b", True),
        ("meta-llama/Llama-3.1-70B", "meta-llama/Llama-3.2-1B", True),
        ("Qwen3-32B", "Qwen3-0.6B", True),
        ("google/gemma-2-27b", "Qwen/Qwen3-0.6B", False),
        ("mistralai/Mistral-7B", "microsoft/phi-4", False),
    ],
)
def test_judge_warnings_flags_a_judge_of_the_candidates_family(
    judge: str, candidate: str, same: bool
) -> None:
    expected = ("judge_same_family",) if same else ()
    assert judge_warnings(judge, candidate) == expected


# A run


def test_a_run_judges_every_pair_and_gives_the_log_and_its_digest(
    tmp_path: Path,
) -> None:
    path = tmp_path / "judgments.jsonl"
    engine = FakeEngine([OK] * 4)

    judgments, digest = run_judge(engine, [task("a"), task("b")], path)

    assert [(j.task_id, j.order) for j in judgments] == [
        ("a", "original_first"),
        ("a", "quantized_first"),
        ("b", "original_first"),
        ("b", "quantized_first"),
    ]
    assert len(lines(path)) == 4
    assert digest == hash_artifact(path)


def test_when_the_engine_fails_the_judgments_so_far_stay_in_the_log(
    tmp_path: Path,
) -> None:
    path = tmp_path / "judgments.jsonl"
    engine = FakeEngine([OK, OK, OK, RuntimeError("boom at C:/secret")])

    with pytest.raises(DomainError) as error:
        run_judge(engine, [task("a"), task("b")], path)

    assert error.value.code == "engine_failed"
    assert "secret" not in error.value.message
    assert [(r["taskId"], r["order"]) for r in lines(path)] == [
        ("a", "original_first"),
        ("a", "quantized_first"),
        ("b", "original_first"),
    ]


def test_a_failure_on_the_first_call_leaves_no_file(tmp_path: Path) -> None:
    path = tmp_path / "judgments.jsonl"
    with pytest.raises(DomainError):
        run_judge(FakeEngine([RuntimeError("boom")]), [task("a")], path)
    assert not path.exists()


def test_the_callback_of_judge_pairs_sees_each_judgment_before_the_next_call() -> None:
    seen: list[str] = []
    engine = FakeEngine([OK, OK, RuntimeError("boom")])

    with pytest.raises(DomainError):
        judge_pairs(
            engine,
            [task("a"), task("b")],
            on_judgment=lambda j: seen.append(f"{j.task_id}:{j.order}"),
        )

    assert seen == ["a:original_first", "a:quantized_first"]


def test_judge_pairs_without_a_callback_works_as_before() -> None:
    assert len(judge_pairs(FakeEngine([OK, OK]), [task("a")])) == 2
