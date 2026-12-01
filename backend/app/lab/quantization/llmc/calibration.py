"""Calibration text for AutoRound: a bounded read and fixed-length token windows."""

import codecs
from pathlib import Path
from typing import TYPE_CHECKING

from app.core.errors import DomainError

if TYPE_CHECKING:
    import torch

# 128 windows of 512 tokens need well under 1 MB of text; the rest is never read
MAX_BYTES = 4 * 1024 * 1024


def read_calibration_text(path: Path, limit: int = MAX_BYTES) -> str:
    """The first `limit` bytes of `path` as UTF-8 text."""
    with path.open("rb") as f:
        raw = f.read(limit)
    # incremental: a character cut by the limit is dropped, not reported as invalid
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        return decoder.decode(raw, final=len(raw) < limit)
    except UnicodeDecodeError:
        raise DomainError(
            "calibration_invalid", "The calibration file is not UTF-8 text."
        ) from None


def calibration_windows(
    ids: "torch.Tensor", samples: int, seqlen: int
) -> list["torch.Tensor"]:
    """Up to `samples` windows of exactly `seqlen` tokens, each shaped (1, seqlen)."""
    # fixed-length windows: AutoRound drops any sample shorter than seqlen
    count = min(samples, ids.numel() // seqlen)
    if count == 0:
        raise DomainError(
            "calibration_too_short",
            f"The calibration text needs at least {seqlen} tokens.",
        )
    windows = ids[: count * seqlen].view(count, seqlen)
    return [windows[i : i + 1] for i in range(count)]
