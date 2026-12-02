"""Issue 75: reference and candidate must be computed in the same dtype.

A KL between a float32 reference and a bfloat16 candidate would measure the dtype,
not the quantization. The reference records its dtype; `compare` refuses a mismatch.
"""

import dataclasses
from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.metrics.compare import compare
from app.lab.evaluation.metrics.tests.test_compare import (
    CANDIDATE,
    HASH,
    TOKENS,
    Source,
    make_reference,
)
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import (
    ReferenceMeta,
    read_reference,
    write_reference,
)


class TypedSource(Source):
    def __init__(self, dtype: str) -> None:
        super().__init__(CANDIDATE)
        self.dtype = dtype


def reference_with(dtype: str | None):  # type: ignore[no-untyped-def]  # test helper
    ref = make_reference()
    return dataclasses.replace(ref, meta=dataclasses.replace(ref.meta, dtype=dtype))


def test_meta_dtype_defaults_to_none_for_older_references() -> None:
    meta = ReferenceMeta("org/m", "d" * 64, HASH, k=2, window=2)
    assert meta.dtype is None


def test_the_dtype_survives_a_write_and_a_read(tmp_path: Path) -> None:
    ref = reference_with("bfloat16")
    write_reference(tmp_path / "r.parquet", ref)
    assert read_reference(tmp_path / "r.parquet").meta.dtype == "bfloat16"


def test_build_reference_records_the_dtype_of_the_source(tmp_path: Path) -> None:
    source = TypedSource("float32")
    build_reference(
        source,
        TOKENS,
        tmp_path / "r.parquet",
        model_id="org/m",
        dataset_hash="d" * 64,
        k=2,
        window=2,
    )
    assert read_reference(tmp_path / "r.parquet").meta.dtype == "float32"


def test_build_reference_given_a_source_without_dtype_records_none(
    tmp_path: Path,
) -> None:
    build_reference(
        Source(CANDIDATE),
        TOKENS,
        tmp_path / "r.parquet",
        model_id="org/m",
        dataset_hash="d" * 64,
        k=2,
        window=2,
    )
    assert read_reference(tmp_path / "r.parquet").meta.dtype is None


def test_compare_given_another_dtype_is_blocked_before_any_run() -> None:
    source = TypedSource("bfloat16")
    with pytest.raises(DomainError) as error:
        compare(reference_with("float32"), source, TOKENS)
    assert error.value.code == "dtype_mismatch"
    assert source.calls == []


def test_compare_given_the_same_dtype_runs() -> None:
    result = compare(reference_with("float32"), TypedSource("float32"), TOKENS)
    assert result.positions == 4


@pytest.mark.parametrize(
    ("reference_dtype", "source_dtype"), [(None, "float32"), ("float32", None)]
)
def test_compare_given_an_unknown_dtype_on_one_side_still_runs(
    reference_dtype: str | None, source_dtype: str | None
) -> None:
    source = Source(CANDIDATE)
    if source_dtype is not None:
        source = TypedSource(source_dtype)
    assert compare(reference_with(reference_dtype), source, TOKENS).positions == 4
