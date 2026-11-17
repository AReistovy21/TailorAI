import os
import threading
from pathlib import Path

import pytest

from app.lab.hardware.profile import build_profile, record_measurement
from app.lab.hardware.profiler import run
from app.lab.hardware.schemas import GpuRead, HardwareRead
from app.lab.hardware.store import PROFILE_FILE, ProfileStore

GPU = "NVIDIA GeForce RTX 3060 Laptop GPU"
TABLE = {GPU: 336.0}


def _hardware(gpu_name: str = GPU) -> HardwareRead:
    return HardwareRead(
        os="Windows",
        os_version="11",
        cpu_count=8,
        ram_total_bytes=16 * 1024**3,
        disk_free_bytes=100 * 1024**3,
        gpus=[GpuRead(name=gpu_name, vram_total_mb=6144, vram_free_mb=5900)],
    )


class FakeProbe:
    def __init__(self, hardware: HardwareRead, on_read: threading.Event | None = None):
        self._hardware = hardware
        self._on_read = on_read

    def read(self) -> HardwareRead:
        if self._on_read is not None:
            self._on_read.set()
        return self._hardware


def test_build_profile_given_no_torch_and_known_gpu_uses_the_lookup(
    tmp_path: Path,
) -> None:
    profile = build_profile(
        FakeProbe(_hardware()), ProfileStore(tmp_path), TABLE, lambda: None
    )

    assert profile.gpus[0].memory_bandwidth_gbs == 336.0
    assert profile.gpus[0].bandwidth_source == "lookup"


def test_build_profile_given_unknown_gpu_and_no_torch_leaves_bandwidth_empty(
    tmp_path: Path,
) -> None:
    profile = build_profile(
        FakeProbe(_hardware("Mystery GPU")), ProfileStore(tmp_path), TABLE, lambda: None
    )

    assert profile.gpus[0].memory_bandwidth_gbs is None
    assert profile.gpus[0].bandwidth_source is None


def test_build_profile_given_previous_benchmark_does_not_benchmark_again(
    tmp_path: Path,
) -> None:
    store = ProfileStore(tmp_path)
    first = build_profile(FakeProbe(_hardware()), store, TABLE, lambda: 330.0)

    def must_not_run() -> float | None:
        raise AssertionError("benchmark ran twice")

    second = build_profile(FakeProbe(_hardware()), store, TABLE, must_not_run, first)

    assert second.gpus[0].memory_bandwidth_gbs == 330.0
    assert second.gpus[0].bandwidth_source == "benchmark"


def test_record_measurement_then_build_profile_prefers_the_measured_value(
    tmp_path: Path,
) -> None:
    store = ProfileStore(tmp_path)

    stored = record_measurement(store, GPU, tokens_per_s=50, model_bytes=5_400_000_000)
    profile = build_profile(FakeProbe(_hardware()), store, TABLE, lambda: 330.0)

    assert stored == pytest.approx(337.5)
    assert profile.gpus[0].bandwidth_source == "measured"
    assert profile.gpus[0].memory_bandwidth_gbs == pytest.approx(337.5)


def test_record_measurement_given_a_second_run_stores_the_mean(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    record_measurement(store, GPU, tokens_per_s=50, model_bytes=5_400_000_000)

    stored = record_measurement(store, GPU, tokens_per_s=40, model_bytes=5_400_000_000)

    assert stored == pytest.approx((337.5 + 270.0) / 2)


def test_read_profile_given_missing_file_returns_none(tmp_path: Path) -> None:
    assert ProfileStore(tmp_path).read_profile(30) is None


def test_read_profile_given_stale_file_returns_none(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    store.write_profile(_hardware())
    path = tmp_path / PROFILE_FILE
    os.utime(path, (path.stat().st_atime, path.stat().st_mtime - 3600))

    assert store.read_profile(30) is None


def test_read_profile_given_corrupt_file_returns_none(tmp_path: Path) -> None:
    (tmp_path / PROFILE_FILE).write_text("{not json", encoding="utf-8")

    assert ProfileStore(tmp_path).read_profile(30) is None


def test_read_profile_given_fresh_file_returns_what_was_written(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    store.write_profile(_hardware())

    assert store.read_profile(30) == _hardware()


def test_run_given_stop_set_during_first_read_writes_one_profile_and_returns(
    tmp_path: Path,
) -> None:
    stop = threading.Event()
    store = ProfileStore(tmp_path)

    run(FakeProbe(_hardware(), on_read=stop), store, TABLE, lambda: None, stop, 0.01)

    profile = store.read_profile(30)
    assert profile is not None
    assert profile.gpus[0].bandwidth_source == "lookup"
