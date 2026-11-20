"""Values of a generation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ResolvedModel:
    # What the engine factory receives: an absolute file path or a served name.
    ref: str
    # Size of the model file; None for a served name (no file to measure).
    size_bytes: int | None


@dataclass(frozen=True)
class Measurement:
    tokens: int
    # Decode speed, first token to last; None with fewer than two tokens.
    tokens_per_second: float | None
