"""What a quantizer plugin must provide, and what it declares about itself."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable

from app.core.jobs.runner import JobContext
from app.lab.recipes.schema import Recipe

Calibration = Literal["none", "optional", "required"]
Output = Literal["file", "folder"]
_CALIBRATIONS = ("none", "optional", "required")
_OUTPUTS = ("file", "folder")


@dataclass(frozen=True)
class PluginMetadata:
    method: str
    formats: frozenset[str]
    calibration: Calibration
    hardware: str  # e.g. "cpu", "cuda"
    typical_seconds: int
    label: str = ""  # shown to the user; empty means the method name
    output: Output = "file"  # one file, or a folder of files

    def __post_init__(self) -> None:
        if self.calibration not in _CALIBRATIONS:
            raise ValueError(f"calibration must be one of {_CALIBRATIONS}")
        if self.output not in _OUTPUTS:
            raise ValueError(f"output must be one of {_OUTPUTS}")
        if not self.label:
            object.__setattr__(self, "label", self.method)
        if not self.formats:
            raise ValueError("a plugin must declare at least one format")


@dataclass(frozen=True)
class Estimate:
    size_bytes: int
    seconds: int


@runtime_checkable
class QuantizerPlugin(Protocol):
    metadata: PluginMetadata

    def can_handle(self, recipe: Recipe) -> bool: ...

    def estimate(self, recipe: Recipe) -> Estimate: ...

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        """Run the quantization and return the artifact path."""
        ...

    def verify(self, artifact: Path) -> bool: ...
