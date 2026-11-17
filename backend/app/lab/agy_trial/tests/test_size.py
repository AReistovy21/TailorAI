import pytest

from app.lab.agy_trial.size import bytes_to_gib


def test_bytes_to_gib_given_zero_returns_zero() -> None:
    assert bytes_to_gib(0) == 0.0


def test_bytes_to_gib_given_one_gib_returns_one() -> None:
    assert bytes_to_gib(1073741824) == 1.0


def test_bytes_to_gib_given_half_gib_returns_half() -> None:
    assert bytes_to_gib(536870912) == 0.5


def test_bytes_to_gib_given_eight_gib_returns_eight() -> None:
    assert bytes_to_gib(8589934592) == 8.0


def test_bytes_to_gib_given_negative_bytes_raises_value_error() -> None:
    with pytest.raises(ValueError):
        bytes_to_gib(-1)
