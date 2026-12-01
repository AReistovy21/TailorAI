"""Calibration text for AutoRound: bounded read, fixed-length windows (real torch)."""

from pathlib import Path

import pytest
import torch

from app.core.errors import DomainError
from app.lab.quantization.llmc.calibration import (
    calibration_windows,
    read_calibration_text,
)


def test_read_given_a_utf8_file_returns_its_text(tmp_path: Path) -> None:
    path = tmp_path / "c.txt"
    path.write_text("caffè e tè", encoding="utf-8")
    assert read_calibration_text(path) == "caffè e tè"


def test_read_given_a_large_file_reads_at_most_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "c.txt"
    path.write_text("a" * 5000, encoding="utf-8")
    assert read_calibration_text(path, limit=1000) == "a" * 1000


def test_read_given_the_limit_inside_a_multibyte_char_drops_only_that_char(
    tmp_path: Path,
) -> None:
    path = tmp_path / "c.txt"
    path.write_text("aè" * 10, encoding="utf-8")  # "è" is two bytes
    assert read_calibration_text(path, limit=5) == "aèa"


def test_read_given_bad_utf8_raises_calibration_invalid(tmp_path: Path) -> None:
    path = tmp_path / "c.txt"
    path.write_bytes(b"ok \xff\xfe not text")
    with pytest.raises(DomainError) as error:
        read_calibration_text(path)
    assert error.value.code == "calibration_invalid"
    assert str(tmp_path) not in error.value.message


def test_windows_given_enough_tokens_cuts_samples_of_seqlen() -> None:
    windows = calibration_windows(torch.arange(25), samples=2, seqlen=10)
    assert [w.shape for w in windows] == [torch.Size([1, 10])] * 2
    assert windows[1][0, 0].item() == 10


def test_windows_given_fewer_tokens_than_samples_keeps_the_full_ones() -> None:
    windows = calibration_windows(torch.arange(25), samples=128, seqlen=10)
    assert len(windows) == 2


def test_windows_given_less_than_one_window_raises_calibration_too_short() -> None:
    with pytest.raises(DomainError) as error:
        calibration_windows(torch.arange(9), samples=128, seqlen=10)
    assert error.value.code == "calibration_too_short"
