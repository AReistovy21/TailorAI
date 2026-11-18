"""Strategies that give the size of a model's weights in bytes."""

from dataclasses import dataclass
from typing import Protocol


class WeightSizer(Protocol):
    def weight_bytes(self) -> int | None: ...


@dataclass(frozen=True)
class FileSize:
    """The real size of a weight file on the Hub."""

    size_bytes: int

    def weight_bytes(self) -> int | None:
        return self.size_bytes


@dataclass(frozen=True)
class Unquantized:
    """Parameters times bits; unknown when the parameter count is."""

    total_parameters: int | None
    bits: int

    def weight_bytes(self) -> int | None:
        if self.total_parameters is None:
            return None
        return self.total_parameters * self.bits // 8
