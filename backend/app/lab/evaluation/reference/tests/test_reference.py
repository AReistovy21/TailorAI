"""P3.1: top-128 reference with residual mass, tokenizer hash, Parquet file, builder.

Hand-computed cases: probabilities are built from `np.log` of exact fractions.
"""

from pathlib import Path

import duckdb
import numpy as np
import pytest

from app.core.errors import DomainError
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import (
    Reference,
    ReferenceMeta,
    read_reference,
    write_reference,
)
from app.lab.evaluation.reference.tokenizer import tokenizer_hash
from app.lab.evaluation.reference.topk import top_k_with_residual

LOGITS = np.log(np.array([[0.5, 0.25, 0.125, 0.125]]))


def test_top_k_given_exact_fractions_keeps_k_and_the_residual_mass() -> None:
    top = top_k_with_residual(LOGITS, k=2)
    assert top.ids.tolist() == [[0, 1]]
    assert top.probs.ravel().tolist() == pytest.approx([0.5, 0.25])
    assert top.residual.tolist() == pytest.approx([0.25])


def test_top_k_given_equal_logits_orders_ties_by_lower_id() -> None:
    top = top_k_with_residual(np.zeros((1, 4)), k=2)
    assert top.ids.tolist() == [[0, 1]]
    assert top.probs.ravel().tolist() == pytest.approx([0.25, 0.25])
    assert top.residual.tolist() == pytest.approx([0.5])


def test_top_k_given_k_larger_than_the_vocabulary_keeps_all_and_zero_residual() -> None:
    top = top_k_with_residual(LOGITS, k=10)
    assert top.ids.shape == (1, 4)
    assert top.residual[0] == 0.0


def test_top_k_given_huge_logits_does_not_overflow() -> None:
    top = top_k_with_residual(np.array([[1000.0, 0.0, -1000.0]]), k=2)
    assert np.isfinite(top.probs).all()
    assert top.probs[0, 0] == pytest.approx(1.0)
    assert top.residual[0] >= 0.0


def test_top_k_given_two_positions_computes_each_row_alone() -> None:
    two = np.vstack([LOGITS, np.zeros((1, 4))])
    top = top_k_with_residual(two, k=2)
    assert top.residual.tolist() == pytest.approx([0.25, 0.5])


def test_tokenizer_hash_ignores_insertion_order_and_sees_a_changed_id() -> None:
    a = tokenizer_hash({"a": 0, "b": 1})
    assert len(a) == 64
    assert a == tokenizer_hash({"b": 1, "a": 0})
    assert a != tokenizer_hash({"a": 1, "b": 0})
    assert a != tokenizer_hash({"a": 0, "b": 1, "c": 2})


META = ReferenceMeta(
    model_id="org/m", dataset_hash="d" * 64, tokenizer_hash="t" * 64, k=2, window=4
)


def _reference() -> Reference:
    top = top_k_with_residual(np.vstack([LOGITS, np.zeros((1, 4))]), k=2)
    return Reference(meta=META, ids=top.ids, probs=top.probs, residual=top.residual)


def test_write_then_read_gives_back_the_same_reference(tmp_path: Path) -> None:
    ref = _reference()
    file = write_reference(tmp_path / "ref.parquet", ref)
    back = read_reference(tmp_path / "ref.parquet")
    assert back.meta == META
    assert back.ids.tolist() == ref.ids.tolist()
    assert back.probs.ravel().tolist() == pytest.approx(ref.probs.ravel().tolist())
    assert back.residual.tolist() == pytest.approx(ref.residual.tolist())
    assert file.size_bytes == (tmp_path / "ref.parquet").stat().st_size
    assert len(file.sha256) == 64


def test_the_file_is_plain_parquet_one_row_per_position(tmp_path: Path) -> None:
    target = tmp_path / "ref.parquet"
    write_reference(target, _reference())
    query = f"select count(*) from read_parquet('{target.as_posix()}')"
    assert duckdb.execute(query).fetchall() == [(2,)]


def test_write_given_mismatched_shapes_is_refused(tmp_path: Path) -> None:
    ref = _reference()
    bad = Reference(
        meta=META, ids=ref.ids, probs=ref.probs[:, :1], residual=ref.residual
    )
    with pytest.raises(DomainError) as err:
        write_reference(tmp_path / "ref.parquet", bad)
    assert err.value.code == "reference_invalid"
    assert not (tmp_path / "ref.parquet").exists()


def test_read_given_a_file_that_is_not_a_reference_is_refused(tmp_path: Path) -> None:
    (tmp_path / "x.parquet").write_bytes(b"not parquet")
    with pytest.raises(DomainError) as err:
        read_reference(tmp_path / "x.parquet")
    assert err.value.code == "reference_unreadable"


class FakeSource:
    """Logits depend only on the token id, so windows can be checked by hand."""

    tokenizer_hash = "t" * 64

    def __init__(self) -> None:
        self.calls: list[list[int]] = []

    def logits(self, token_ids: list[int]) -> np.ndarray:
        self.calls.append(list(token_ids))
        out = np.zeros((len(token_ids), 8))
        for row, token in enumerate(token_ids):
            out[row, token % 8] = 5.0
        return out


def test_build_given_ten_tokens_and_window_four_reads_three_windows(
    tmp_path: Path,
) -> None:
    source = FakeSource()
    out = tmp_path / "ref.parquet"
    file = build_reference(
        source,
        list(range(10)),
        out,
        model_id="org/m",
        dataset_hash="d" * 64,
        k=3,
        window=4,
    )
    assert source.calls == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]
    ref = read_reference(out)
    assert ref.ids.shape == (10, 3)
    assert ref.ids[9, 0] == 1  # token 9 peaks at 9 % 8
    assert ref.meta == ReferenceMeta("org/m", "d" * 64, "t" * 64, 3, 4)
    assert file.size_bytes == out.stat().st_size
    assert list(tmp_path.glob("*.partial")) == []


def test_build_given_no_tokens_is_refused(tmp_path: Path) -> None:
    with pytest.raises(DomainError) as err:
        build_reference(
            FakeSource(),
            [],
            tmp_path / "r.parquet",
            model_id="m",
            dataset_hash="d",
            k=3,
            window=4,
        )
    assert err.value.code == "reference_empty"


def test_build_given_a_source_that_fails_leaves_no_file(tmp_path: Path) -> None:
    class Broken(FakeSource):
        def logits(self, token_ids: list[int]) -> np.ndarray:
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        build_reference(
            Broken(),
            [1, 2],
            tmp_path / "r.parquet",
            model_id="m",
            dataset_hash="d",
            k=3,
            window=4,
        )
    assert list(tmp_path.iterdir()) == []
