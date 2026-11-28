"""P3.1: build_reference refuses a window or k below 1 before calling the source."""

from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.tests.test_reference import FakeSource


@pytest.mark.parametrize(("k", "window"), [(0, 4), (3, 0), (3, -1)])
def test_build_given_k_or_window_below_one_is_refused(
    tmp_path: Path, k: int, window: int
) -> None:
    source = FakeSource()
    with pytest.raises(DomainError) as err:
        build_reference(
            source,
            [1, 2],
            tmp_path / "r.parquet",
            model_id="m",
            dataset_hash="d",
            k=k,
            window=window,
        )
    assert err.value.code == "reference_invalid"
    assert source.calls == []
    assert list(tmp_path.iterdir()) == []
