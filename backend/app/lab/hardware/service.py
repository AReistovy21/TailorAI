"""Hardware inventory use case."""

from collections.abc import Mapping

from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.profile import build_profile
from app.lab.hardware.schemas import HardwareRead
from app.lab.hardware.store import ProfileStore

PROFILE_MAX_AGE_SECONDS: float = 30.0


def get_hardware(
    probe: HardwareProbe, store: ProfileStore, table: Mapping[str, float]
) -> HardwareRead:
    """The daemon's profile when it is fresh, else a live read without the benchmark."""
    profile = store.read_profile(PROFILE_MAX_AGE_SECONDS)
    if profile is not None:
        return profile
    return build_profile(probe, store, table, benchmark=lambda: None)
