"""Hardware inventory use case."""

from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.schemas import HardwareRead


def get_hardware(probe: HardwareProbe) -> HardwareRead:
    """The components of this machine."""
    return probe.read()
