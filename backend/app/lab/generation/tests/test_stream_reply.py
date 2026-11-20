"""P1.15: the generation job body: tokens as log lines, measured speed, calibration."""

import json
import uuid
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest

from app.core.jobs.runner import JobFailure
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.generation.domain import Measurement, ResolvedModel
from app.lab.generation.service import run_generation, stream_reply
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore

REQUEST = GenerationRequest(prompt="hi", max_tokens=100)


class FakeCtx:
    def __init__(self, cancelled: bool = False) -> None:
        self.job_id = uuid.uuid4()
        self.logs: list[str] = []
        self.progress: list[int] = []
        self.cancelled = cancelled

    def log(self, line: str) -> None:
        self.logs.append(line)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        self.progress.append(percent)

    def is_cancelled(self) -> bool:
        return self.cancelled


class FakeEngine:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.stream_closed = False
        self.closed = False

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        try:
            for text in self.tokens:
                yield TokenEvent(text)
        finally:
            self.stream_closed = True

    def close(self) -> None:
        self.closed = True


def _clock(*times: float) -> Iterator[float]:
    return iter(times)


def test_stream_reply_given_tokens_logs_one_json_line_each() -> None:
    ctx = FakeCtx()

    stream_reply(
        ctx, FakeEngine(["He", "llo", "\n"]), REQUEST, _clock(1, 2, 3).__next__
    )

    assert [json.loads(line) for line in ctx.logs] == [
        {"text": "He"},
        {"text": "llo"},
        {"text": "\n"},
    ]


def test_stream_reply_given_five_tokens_measures_decode_speed() -> None:
    # (5 - 1) tokens between the first (t=10) and the last (t=12): 4 / 2 = 2 tokens/s
    clock = _clock(10.0, 10.5, 11.0, 11.5, 12.0).__next__

    result = stream_reply(FakeCtx(), FakeEngine(list("abcde")), REQUEST, clock)

    assert result == Measurement(tokens=5, tokens_per_second=2.0)


def test_stream_reply_given_one_token_has_no_speed() -> None:
    result = stream_reply(FakeCtx(), FakeEngine(["a"]), REQUEST, _clock(1.0).__next__)

    assert result == Measurement(tokens=1, tokens_per_second=None)


def test_stream_reply_given_a_cancelled_job_stops_and_closes_the_stream() -> None:
    engine = FakeEngine(["x"] * 50)
    ctx = FakeCtx(cancelled=True)

    result = stream_reply(ctx, engine, REQUEST, lambda: 0.0)

    assert result.tokens < 50
    assert engine.stream_closed is True


def test_stream_reply_progress_never_reaches_100_before_the_job_ends() -> None:
    ctx = FakeCtx()

    stream_reply(
        ctx,
        FakeEngine(["a"] * 10),
        GenerationRequest(prompt="hi", max_tokens=10),
        lambda: 0.0,
    )

    assert ctx.progress and max(ctx.progress) <= 99


class FakeProbe:
    """First read: before the engine starts; later reads: while it is loaded."""

    def __init__(self, gpus: list[Gpu], loaded: list[Gpu] | None = None) -> None:
        self.gpus = gpus
        self.loaded = gpus if loaded is None else loaded
        self.reads = 0

    def read(self) -> Hardware:
        self.reads += 1
        gpus = self.gpus if self.reads == 1 else self.loaded
        return Hardware("Windows", "11", 8, 2**36, 2**40, gpus)


GPU = Gpu(name="RTX 3090", vram_total_mb=24576, vram_free_mb=24000)
# 5_000_000_000 bytes = 4768 MiB of weights; 5100 MiB less free VRAM = it ran on the GPU.
GPU_LOADED = Gpu(name="RTX 3090", vram_total_mb=24576, vram_free_mb=18900)


class BrokenStore(ProfileStore):
    def write_calibration(self, values: dict[str, float]) -> None:
        raise OSError("disk full")


def _run(
    tmp_path: Path,
    model: ResolvedModel,
    gpus: list[Gpu],
    engine: FakeEngine | None = None,
    loaded: list[Gpu] | None = None,
    store: ProfileStore | None = None,
) -> tuple[FakeCtx, ProfileStore, FakeEngine]:
    engine = engine or FakeEngine(list("abcde"))
    store = store or ProfileStore(tmp_path)
    ctx = FakeCtx()
    run_generation(
        ctx,
        lambda: engine,
        REQUEST,
        model,
        FakeProbe(gpus, loaded),
        store,
        _clock(10.0, 10.5, 11.0, 11.5, 12.0).__next__,
    )
    return ctx, store, engine


def test_run_generation_given_the_weights_in_vram_recalibrates_the_bandwidth(
    tmp_path: Path,
) -> None:
    ctx, store, engine = _run(
        tmp_path, ResolvedModel("/m.gguf", 5_000_000_000), [GPU], loaded=[GPU_LOADED]
    )

    # 2 tokens/s * 5e9 bytes / 1e9 / 0.8 = 12.5 GB/s
    assert store.read_calibration() == {"RTX 3090": 12.5}
    assert json.loads(ctx.logs[-1]) == {
        "done": {"tokens": 5, "tokensPerSecond": 2.0, "calibrated": True}
    }
    assert engine.closed is True


@pytest.mark.parametrize(
    ("model", "gpus"),
    [
        (ResolvedModel("served-name", None), [GPU]),  # size unknown
        (ResolvedModel("/m.gguf", 30_000_000_000), [GPU]),  # larger than the VRAM
        (ResolvedModel("/m.gguf", 5_000_000_000), []),  # no GPU
    ],
)
def test_run_generation_given_no_reliable_measurement_does_not_calibrate(
    tmp_path: Path, model: ResolvedModel, gpus: list[Gpu]
) -> None:
    ctx, store, _ = _run(tmp_path, model, gpus)

    assert store.read_calibration() == {}
    assert json.loads(ctx.logs[-1])["done"]["calibrated"] is False


def test_run_generation_given_no_vram_change_the_model_ran_on_the_cpu_and_is_not_used(
    tmp_path: Path,
) -> None:
    ctx, store, _ = _run(tmp_path, ResolvedModel("/m.gguf", 5_000_000_000), [GPU])

    assert store.read_calibration() == {}
    assert json.loads(ctx.logs[-1])["done"]["calibrated"] is False


def test_run_generation_given_a_store_that_cannot_write_still_finishes_the_reply(
    tmp_path: Path,
) -> None:
    ctx, _, _ = _run(
        tmp_path,
        ResolvedModel("/m.gguf", 5_000_000_000),
        [GPU],
        loaded=[GPU_LOADED],
        store=BrokenStore(tmp_path),
    )

    assert json.loads(ctx.logs[-1])["done"]["calibrated"] is False


def test_run_generation_given_an_engine_that_cannot_start_fails_without_the_text(
    tmp_path: Path,
) -> None:
    def broken() -> FakeEngine:
        raise RuntimeError("cannot open C:\\secret\\m.gguf")

    with pytest.raises(JobFailure) as failure:
        run_generation(
            FakeCtx(),
            broken,
            REQUEST,
            ResolvedModel("served", None),
            FakeProbe([]),
            ProfileStore(tmp_path),
            lambda: 0.0,
        )

    assert failure.value.code == "engine_start_failed"
    assert "secret" not in failure.value.message


def test_run_generation_given_an_engine_not_installed_fails_the_job(
    tmp_path: Path,
) -> None:
    def missing() -> FakeEngine:
        raise EngineNotInstalledError("llama.cpp")

    with pytest.raises(JobFailure) as failure:
        run_generation(
            FakeCtx(),
            missing,
            REQUEST,
            ResolvedModel("served", None),
            FakeProbe([]),
            ProfileStore(tmp_path),
            lambda: 0.0,
        )

    assert failure.value.code == "engine_not_installed"


def test_run_generation_given_a_failing_engine_closes_it_and_fails_the_job(
    tmp_path: Path,
) -> None:
    class Broken(FakeEngine):
        def stream(
            self, request: GenerationRequest
        ) -> Generator[TokenEvent, None, None]:
            raise RuntimeError("secret path C:\\x")
            yield  # pragma: no cover

    engine = Broken([])

    with pytest.raises(JobFailure) as failure:
        _run(tmp_path, ResolvedModel("served", None), [], engine)

    assert failure.value.code == "generation_failed"
    assert "secret" not in failure.value.message
    assert engine.closed is True
