"""P1.6: the download job: SHA-256 check, size check, cancel, no partial files."""

import hashlib
import io
import uuid
from pathlib import Path
from typing import IO

import pytest

from app.core.jobs.runner import JobFailure
from app.lab.downloads.domain import DownloadPlan
from app.lab.downloads.service import run_download

DATA = b"0123456789" * 100  # 1000 bytes
SHA = hashlib.sha256(DATA).hexdigest()


class FakeCtx:
    def __init__(self, cancel_after_reads: int | None = None) -> None:
        self.job_id = uuid.uuid4()
        self.logs: list[str] = []
        self.progress: list[int] = []
        self.speeds: list[tuple[int | None, int | None]] = []
        self.reads = 0
        self.cancel_after_reads = cancel_after_reads

    def log(self, line: str) -> None:
        self.logs.append(line)

    def set_progress(
        self,
        percent: int,
        message: str | None = None,
        bytes_per_second: int | None = None,
        eta_seconds: int | None = None,
    ) -> None:
        self.progress.append(percent)
        self.speeds.append((bytes_per_second, eta_seconds))

    def is_cancelled(self) -> bool:
        return (
            self.cancel_after_reads is not None
            and self.reads >= self.cancel_after_reads
        )


class FakeSource:
    def __init__(
        self, data: bytes = DATA, ctx: FakeCtx | None = None, fail_after: int = -1
    ) -> None:
        self.data, self.ctx, self.fail_after = data, ctx, fail_after
        self.opened: list[tuple[str, str]] = []

    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        self.opened.append((model_id, file_name))
        source = self

        class Stream(io.BytesIO):
            def read(self, size: int | None = -1) -> bytes:
                if source.ctx is not None:
                    source.ctx.reads += 1
                if source.fail_after >= 0 and self.tell() >= source.fail_after:
                    raise OSError("connection reset")
                return super().read(size)

        return Stream(self.data)


def _plan(tmp_path: Path, size: int = len(DATA), sha: str = SHA) -> DownloadPlan:
    return DownloadPlan(
        model_id="org/name",
        file_name="model.gguf",
        size_bytes=size,
        sha256=sha,
        destination=tmp_path / "models" / "org" / "name" / "model.gguf",
    )


def _files(tmp_path: Path) -> list[Path]:
    return sorted(p for p in tmp_path.rglob("*") if p.is_file())


def _run(
    ctx: FakeCtx, plan: DownloadPlan, source: FakeSource, **kwargs: object
) -> None:
    run_download(ctx, plan, source, chunk_size=100, check_interval_s=0.0, **kwargs)  # type: ignore[arg-type]  # test helper


def test_run_download_given_matching_hash_leaves_exactly_the_file(
    tmp_path: Path,
) -> None:
    ctx, plan = FakeCtx(), _plan(tmp_path)

    _run(ctx, plan, FakeSource())

    assert _files(tmp_path) == [plan.destination]
    assert plan.destination.read_bytes() == DATA
    assert ctx.progress == sorted(ctx.progress)
    assert all(0 <= p <= 100 for p in ctx.progress)
    assert ctx.progress[-1] >= 90


def test_run_download_given_wrong_sha256_fails_and_deletes_everything(
    tmp_path: Path,
) -> None:
    plan = _plan(tmp_path, sha="0" * 64)

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), plan, FakeSource())

    assert caught.value.code == "sha256_mismatch"
    assert _files(tmp_path) == []


def test_run_download_given_wrong_hash_keeps_the_previous_good_file(
    tmp_path: Path,
) -> None:
    plan = _plan(tmp_path, sha="0" * 64)
    plan.destination.parent.mkdir(parents=True)
    plan.destination.write_bytes(b"older good copy")

    with pytest.raises(JobFailure):
        _run(FakeCtx(), plan, FakeSource())

    assert plan.destination.read_bytes() == b"older good copy"
    assert _files(tmp_path) == [plan.destination]


def test_run_download_given_more_bytes_than_the_hub_size_fails(
    tmp_path: Path,
) -> None:
    plan = _plan(tmp_path, size=500)

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), plan, FakeSource())

    assert caught.value.code == "size_mismatch"
    assert _files(tmp_path) == []


def test_run_download_given_fewer_bytes_than_the_hub_size_fails(
    tmp_path: Path,
) -> None:
    plan = _plan(tmp_path, size=2000)

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), plan, FakeSource())

    assert caught.value.code == "size_mismatch"
    assert _files(tmp_path) == []


def test_run_download_given_connection_dropped_fails_and_deletes_the_part(
    tmp_path: Path,
) -> None:
    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), _plan(tmp_path), FakeSource(fail_after=300))

    assert caught.value.code == "download_interrupted"
    assert "connection reset" not in str(caught.value)
    assert _files(tmp_path) == []


def test_run_download_given_cancel_stops_and_deletes_the_part(tmp_path: Path) -> None:
    ctx = FakeCtx(cancel_after_reads=2)

    _run(ctx, _plan(tmp_path), FakeSource(ctx=ctx))

    assert _files(tmp_path) == []
    assert ctx.reads < 10  # stopped long before the 1000 bytes were read


def test_run_download_given_too_little_disk_fails_before_opening_the_source(
    tmp_path: Path,
) -> None:
    source = FakeSource()

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), _plan(tmp_path), source, disk_free=lambda _path: 10)

    assert caught.value.code == "disk_full"
    assert source.opened == []
    assert _files(tmp_path) == []


def test_run_download_logs_do_not_hold_absolute_paths(tmp_path: Path) -> None:
    ctx = FakeCtx()

    _run(ctx, _plan(tmp_path), FakeSource())

    assert ctx.logs
    assert all(str(tmp_path) not in line for line in ctx.logs)


def test_run_download_given_cancel_after_the_last_check_does_not_install_the_file(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx(cancel_after_reads=11)  # true only once the stream hit EOF

    _run(ctx, _plan(tmp_path), FakeSource(ctx=ctx))

    assert _files(tmp_path) == []


def test_run_download_given_a_destination_outside_the_models_root_fails(
    tmp_path: Path,
) -> None:
    plan = DownloadPlan(
        model_id="org/name",
        file_name="model.gguf",
        size_bytes=len(DATA),
        sha256=SHA,
        destination=tmp_path / "elsewhere" / "model.gguf",
        models_root=tmp_path / "models",
    )
    source = FakeSource()

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), plan, source)

    assert caught.value.code == "unsafe_path"
    assert source.opened == []


def test_run_download_given_a_symlinked_org_creates_no_folder_outside(
    tmp_path: Path,
) -> None:
    root, outside = tmp_path / "models", tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    try:
        (root / "org").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    plan = DownloadPlan(
        model_id="org/name",
        file_name="model.gguf",
        size_bytes=len(DATA),
        sha256=SHA,
        destination=root / "org" / "name" / "model.gguf",
        models_root=root,
    )

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), plan, FakeSource())

    assert caught.value.code == "unsafe_path"
    assert list(outside.iterdir()) == []  # not even the `name` folder


def test_run_download_reports_speed_and_time_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ticks = iter(range(1000))
    monkeypatch.setattr(
        "app.lab.downloads.service.time.monotonic", lambda: float(next(ticks))
    )
    ctx = FakeCtx()

    _run(ctx, _plan(tmp_path), FakeSource())

    # 100-byte chunks, one clock tick per chunk: 100 B/s, 900 B left -> 9 s.
    assert ctx.speeds[0] == (100, 9)
    assert ctx.speeds[1] == (100, 8)


def test_run_download_reports_an_eta_beyond_32_bits_for_a_stalled_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ticks = iter(range(1000))
    monkeypatch.setattr(
        "app.lab.downloads.service.time.monotonic", lambda: float(next(ticks))
    )
    ctx = FakeCtx()

    with pytest.raises(JobFailure):  # the fake serves 1000 bytes, not 1 TB
        _run(
            ctx,
            _plan(tmp_path, size=10**12),
            FakeSource(),
            disk_free=lambda _path: 10**13,
        )

    # 100 B/s with 10**12 bytes left: ceil((10**12 - 100) / 100) seconds.
    assert ctx.speeds[0] == (100, 9_999_999_999)
