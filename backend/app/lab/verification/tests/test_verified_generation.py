"""P7.2: generate, verify, retry with a higher temperature (fake engine)."""

import json
from collections.abc import Generator
from pathlib import Path

import pytest

from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.verification.gates import GateResult
from app.lab.verification.service import (
    DONE_CODE_MAX,
    attempt_temperature,
    extract_code,
    run_gates,
    run_verified_generation,
)
from app.lab.verification.tests.fakes import FakeSandbox


class FakeCtx:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def log(self, line: str) -> None:
        self.lines.append(line)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        return

    def is_cancelled(self) -> bool:
        return False


class ScriptedEngine:
    """Answers each `stream` call with the next answer, in two tokens."""

    def __init__(self, answers: list[str]) -> None:
        self.answers = answers
        self.temperatures: list[float | None] = []
        self.closed = False

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        self.temperatures.append(request.temperature)
        answer = self.answers[min(len(self.temperatures), len(self.answers)) - 1]
        half = len(answer) // 2
        yield TokenEvent(answer[:half])
        yield TokenEvent(answer[half:])

    def close(self) -> None:
        self.closed = True


def _run(
    tmp_path: Path,
    engine: ScriptedEngine,
    max_attempts: int = 3,
    start: float = 0.2,
    step: float = 0.2,
) -> list[dict[str, object]]:
    ctx = FakeCtx()
    run_verified_generation(
        ctx,
        lambda: engine,
        GenerationRequest(prompt="write code", max_tokens=64, chat=True),
        lambda code, _cancel: run_gates(
            FakeSandbox(), tmp_path, "python", code, ["syntax"], 5
        ),
        max_attempts,
        start,
        step,
    )
    return [json.loads(line) for line in ctx.lines]


# --- extract_code ------------------------------------------------------------


def test_extract_code_given_a_fenced_block_returns_its_body() -> None:
    answer = "Here you go:\n```python\nprint(1)\n```\nDone."

    assert extract_code(answer) == "print(1)\n"


def test_extract_code_given_no_fence_returns_the_whole_answer() -> None:
    assert extract_code("print(2)\n") == "print(2)\n"


def test_extract_code_given_two_fences_returns_the_first() -> None:
    answer = "```python\na = 1\n```\ntext\n```\nb = 2\n```"

    assert extract_code(answer) == "a = 1\n"


def test_extract_code_given_a_fence_without_language_returns_its_body() -> None:
    assert extract_code('```\n{"a": 1}\n```') == '{"a": 1}\n'


# --- attempt_temperature -------------------------------------------------------


@pytest.mark.parametrize(
    ("retry", "expected"), [(0, 0.2), (1, 0.4), (2, 0.6), (3, 0.8), (4, 1.0)]
)
def test_attempt_temperature_given_retries_adds_the_step(
    retry: int, expected: float
) -> None:
    assert attempt_temperature(0.2, 0.2, retry) == pytest.approx(expected)


def test_attempt_temperature_never_goes_above_one() -> None:
    assert attempt_temperature(0.9, 0.5, 4) == 1.0


# --- the loop ----------------------------------------------------------------


def test_verified_generation_given_two_failures_then_a_pass_stops_at_attempt_3(
    tmp_path: Path,
) -> None:
    engine = ScriptedEngine(
        ["def (:", "```python\nx = (\n```", "```python\nprint(1)\n```"]
    )

    lines = _run(tmp_path, engine, max_attempts=5)

    assert engine.temperatures == pytest.approx([0.2, 0.4, 0.6])
    attempts = lines[:-1]
    assert [a["attempt"] for a in attempts] == [1, 2, 3]
    assert [a["temperature"] for a in attempts] == pytest.approx([0.2, 0.4, 0.6])
    assert [a["gates"][0]["passed"] for a in attempts] == [False, False, True]  # type: ignore[index]
    assert attempts[0]["gates"][0]["gate"] == "syntax"  # type: ignore[index]
    assert lines[-1]["done"] == {
        "passed": True,
        "attempts": 3,
        "code": "print(1)\n",
        "codeTruncated": False,
    }
    assert engine.closed


def test_verified_generation_given_no_pass_ends_with_passed_false_and_last_code(
    tmp_path: Path,
) -> None:
    engine = ScriptedEngine(["def (:", "def (:", "x = ("])

    lines = _run(tmp_path, engine, max_attempts=3)

    assert len(lines) == 4
    assert lines[-1] == {
        "done": {
            "passed": False,
            "attempts": 3,
            "code": "x = (",
            "codeTruncated": False,
        }
    }
    assert engine.closed


def test_verified_generation_never_sends_a_temperature_above_one(
    tmp_path: Path,
) -> None:
    engine = ScriptedEngine(["def (:"])

    _run(tmp_path, engine, max_attempts=5, start=0.7, step=0.5)

    assert engine.temperatures == pytest.approx([0.7, 1.0, 1.0, 1.0, 1.0])


def test_verified_generation_does_not_log_tokens(tmp_path: Path) -> None:
    engine = ScriptedEngine(["print(1)\n"])

    lines = _run(tmp_path, engine)

    assert all("text" not in line for line in lines)
    assert len(lines) == 2


# --- the done line: code cut at DONE_CODE_MAX characters ------------------------

LINE_MAX = 16000  # the job runner cuts longer log lines


def _done_line(code: str) -> str:
    ctx = FakeCtx()
    run_verified_generation(
        ctx,
        lambda: ScriptedEngine([code]),
        GenerationRequest(prompt="write code", max_tokens=64, chat=True),
        lambda _code, _cancel: [],
        1,
        0.2,
        0.2,
    )
    return ctx.lines[-1]


def test_done_given_12000_characters_keeps_the_code_whole() -> None:
    code = "x" * 12000

    done = json.loads(_done_line(code))["done"]

    assert DONE_CODE_MAX == 12000
    assert done["code"] == code
    assert done["codeTruncated"] is False


def test_done_given_12001_characters_cuts_at_12000_and_flags_it() -> None:
    line = _done_line("y" * 12001)

    done = json.loads(line)["done"]  # still valid JSON
    assert done["code"] == "y" * 12000
    assert done["codeTruncated"] is True
    assert len(line) < LINE_MAX


@pytest.mark.parametrize("char", ["é", "漢", "😀"])
def test_done_given_multi_byte_characters_counts_characters_and_fits_a_line(
    char: str,
) -> None:
    line = _done_line(char * 12001)

    done = json.loads(line)["done"]
    assert done["code"] == char * 12000
    assert done["codeTruncated"] is True
    assert len(line) < LINE_MAX


@pytest.mark.parametrize("char", [chr(10), chr(34), chr(1)])  # newline, quote, control
def test_done_given_characters_json_escapes_still_fits_a_line(char: str) -> None:
    line = _done_line("a" + char * 11999)

    done = json.loads(line)["done"]
    assert len(line) < LINE_MAX
    assert done["codeTruncated"] is True
    assert ("a" + char * 11999).startswith(done["code"])


# --- cancel ----------------------------------------------------------------


def test_verified_generation_given_a_cancel_during_the_gates_stops_at_once(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx()
    engine = ScriptedEngine(["def (:"])
    cancelled: list[bool] = []

    def check(code: str, should_cancel: object) -> list[GateResult]:
        assert should_cancel == ctx.is_cancelled  # the gates can see the cancel
        cancelled.append(True)
        ctx.is_cancelled = lambda: True  # type: ignore[method-assign]
        return [GateResult("execute", False, "cancelled")]

    run_verified_generation(
        ctx,
        lambda: engine,
        GenerationRequest(prompt="write code", max_tokens=64, chat=True),
        check,
        5,
        0.2,
        0.2,
    )

    assert len(engine.temperatures) == 1
    assert ctx.lines == []
    assert engine.closed


def test_verified_generation_given_a_job_cancelled_while_queued_never_starts_the_engine(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx()
    ctx.is_cancelled = lambda: True  # type: ignore[method-assign]
    started: list[bool] = []

    def make_engine() -> ScriptedEngine:
        started.append(True)
        return ScriptedEngine(["print(1)"])

    run_verified_generation(
        ctx,
        make_engine,
        GenerationRequest(prompt="write code", max_tokens=64, chat=True),
        lambda _code, _cancel: [],
        3,
        0.2,
        0.2,
    )

    assert started == []
    assert ctx.lines == []
