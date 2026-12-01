"""P3.3: prompts from the user's dataset and a sequential speed run (fake clock).

The fake clock only moves when the fake engine "produces" a token, so every number
below is worked out on paper.
"""

from collections.abc import Generator

import pytest

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.evaluation.speed.prompts import prompts_from_text
from app.lab.evaluation.speed.runner import SpeedReport, run_speed


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeEngine:
    """Each call consumes one script: the seconds before each token it yields."""

    def __init__(self, clock: Clock, scripts: list[list[float]]) -> None:
        self._clock = clock
        self._scripts = scripts
        self.requests: list[GenerationRequest] = []
        self.closed = 0

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        self.requests.append(request)
        script = self._scripts.pop(0)
        try:
            for delay in script:
                self._clock.now += delay
                yield TokenEvent("x")
        finally:
            self.closed += 1

    def close(self) -> None:
        pass


def test_prompts_split_on_blank_lines_and_drop_empty_ones() -> None:
    text = "a b\n\nc d e\n\n\n  \nf"
    assert prompts_from_text(text, max_prompts=10) == ["a b", "c d e", "f"]


def test_prompts_keep_only_the_first_max_prompts() -> None:
    assert prompts_from_text("one\n\ntwo\n\nthree", max_prompts=2) == ["one", "two"]


def test_prompts_given_a_text_without_content_raises() -> None:
    with pytest.raises(DomainError) as error:
        prompts_from_text("\n\n   \n", max_prompts=3)
    assert error.value.code == "dataset_empty"


def test_prompts_given_a_non_positive_limit_raises() -> None:
    with pytest.raises(DomainError) as error:
        prompts_from_text("a", max_prompts=0)
    assert error.value.code == "metrics_invalid"


def test_run_speed_gives_the_hand_computed_report() -> None:
    clock = Clock()
    # request 1: tokens after 0.5, 0.2, 0.2, 0.2 -> ttft 0.5, tpot 0.2, 4 tokens
    # request 2: tokens after 0.3, 0.1 -> ttft 0.3, tpot 0.1, 2 tokens
    engine = FakeEngine(clock, [[0.5, 0.2, 0.2, 0.2], [0.3, 0.1]])
    report = run_speed(engine, ["p1", "p2"], max_tokens=128, clock=clock)
    assert isinstance(report, SpeedReport)
    assert report.requests == 2 and report.output_tokens == 6
    assert report.wall_s == pytest.approx(1.5)
    assert report.throughput_tokens_per_s == pytest.approx(4.0)  # 6 / 1.5
    # ttft values [0.5, 0.3]: p50 0.4, p90 0.3 + 0.9 * 0.2 = 0.48, p99 0.498
    assert report.ttft.p50 == pytest.approx(0.4)
    assert report.ttft.p90 == pytest.approx(0.48)
    assert report.ttft.p99 == pytest.approx(0.498)
    # tpot values [0.2, 0.1]: p50 0.15, p95 0.1 + 0.95 * 0.1 = 0.195
    assert report.tpot is not None
    assert report.tpot.p50 == pytest.approx(0.15)
    assert report.tpot.p95 == pytest.approx(0.195)


def test_run_speed_sends_every_prompt_with_the_token_limit() -> None:
    clock = Clock()
    engine = FakeEngine(clock, [[0.1, 0.1], [0.1, 0.1]])
    run_speed(engine, ["first", "second"], max_tokens=64, clock=clock)
    assert [(r.prompt, r.max_tokens) for r in engine.requests] == [
        ("first", 64),
        ("second", 64),
    ]
    assert engine.closed == 2  # every stream is closed


def test_run_speed_given_only_single_token_answers_has_no_tpot() -> None:
    clock = Clock()
    engine = FakeEngine(clock, [[0.2], [0.4]])
    report = run_speed(engine, ["a", "b"], max_tokens=1, clock=clock)
    assert report.tpot is None and report.output_tokens == 2


def test_run_speed_given_no_prompts_raises() -> None:
    clock = Clock()
    with pytest.raises(DomainError) as error:
        run_speed(FakeEngine(clock, []), [], max_tokens=8, clock=clock)
    assert error.value.code == "metrics_invalid"


def test_run_speed_given_an_engine_that_fails_raises_a_clean_error() -> None:
    clock = Clock()

    class Broken(FakeEngine):
        def stream(
            self, request: GenerationRequest
        ) -> Generator[TokenEvent, None, None]:
            raise RuntimeError("CUDA error at /secret/path")
            yield TokenEvent("never")  # pragma: no cover  # makes this a generator

    with pytest.raises(DomainError) as error:
        run_speed(Broken(clock, []), ["a"], max_tokens=8, clock=clock)
    assert error.value.code == "engine_failed"
    assert "secret" not in error.value.message
