"""Files shared by the profiler daemon and the backend, in the data directory.

The daemon writes `hardware_profile.json`; the backend writes
`bandwidth_calibration.json` after a real run. Two files, so neither process
overwrites the other's data.
"""

import json
import os
import time
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.lab.hardware.domain import Hardware

PROFILE_FILE: str = "hardware_profile.json"
CALIBRATION_FILE: str = "bandwidth_calibration.json"
_HARDWARE = TypeAdapter(Hardware)


class ProfileStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def read_profile(self, max_age_seconds: float) -> Hardware | None:
        """The daemon's last profile, or None if missing, stale or unreadable."""
        path = self._directory / PROFILE_FILE
        try:
            if time.time() - path.stat().st_mtime > max_age_seconds:
                return None
            return _HARDWARE.validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError):
            return None

    def write_profile(self, profile: Hardware) -> None:
        self._write(PROFILE_FILE, _HARDWARE.dump_json(profile).decode())

    def read_calibration(self) -> dict[str, float]:
        """GPU name to measured peak bandwidth in GB/s."""
        try:
            raw: dict[str, float] = json.loads(
                (self._directory / CALIBRATION_FILE).read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            return {}
        return raw

    def write_calibration(self, calibration: dict[str, float]) -> None:
        self._write(CALIBRATION_FILE, json.dumps(calibration))

    def _write(self, name: str, text: str) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        temporary = self._directory / f"{name}.tmp"
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, self._directory / name)  # readers never see half a file
