"""The profiler daemon: `uv run python -m app.lab.hardware.profiler`.

A separate process that refreshes the hardware profile every few seconds and
writes it to the data directory; the backend and the engines read the file.
"""

import logging
import signal
import threading
from collections.abc import Mapping
from types import FrameType

from app.core.settings import lab_data_dir_from_env
from app.lab.hardware.benchmark import benchmark_bandwidth_gbs
from app.lab.hardware.domain import Hardware
from app.lab.hardware.lookup import load_bandwidth_table
from app.lab.hardware.probe import HardwareProbe, SystemProbe
from app.lab.hardware.profile import Benchmark, build_profile
from app.lab.hardware.store import ProfileStore
from app.lab.hardware.vram_bench import benchmark_bandwidth_triton

REFRESH_SECONDS: float = 5.0
logger = logging.getLogger(__name__)


def measure_bandwidth() -> float | None:
    """Triton kernels first; the PyTorch copy test when they cannot run."""
    return benchmark_bandwidth_triton() or benchmark_bandwidth_gbs()


def run(
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    benchmark: Benchmark,
    stop: threading.Event,
    interval: float = REFRESH_SECONDS,
) -> None:
    """Refresh the profile until `stop` is set; a failed write keeps the loop alive."""
    previous: Hardware | None = None
    while not stop.is_set():
        try:
            previous = build_profile(probe, store, table, benchmark, previous)
            store.write_profile(previous)
        except OSError:  # a locked or full disk may clear up on its own
            logger.exception("could not refresh the hardware profile")
        stop.wait(interval)


def main() -> None:
    stop = threading.Event()

    def _stop(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    run(
        SystemProbe(),
        ProfileStore(lab_data_dir_from_env()),
        load_bandwidth_table(),
        measure_bandwidth,
        stop,
    )


if __name__ == "__main__":
    main()
