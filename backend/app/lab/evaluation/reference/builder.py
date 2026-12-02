"""Build a reference file from any source of next-token logits."""

from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

from app.core.errors import DomainError
from app.lab.artifacts.hashing import ArtifactDigest
from app.lab.evaluation.reference.parquet import (
    Reference,
    ReferenceMeta,
    write_reference,
)
from app.lab.evaluation.reference.topk import TopK, top_k_with_residual


class LogitsSource(Protocol):
    """A model that gives, for each position, the logits of the next token."""

    @property
    def tokenizer_hash(self) -> str: ...

    def logits(self, token_ids: list[int]) -> npt.NDArray[np.floating]:
        """Shape (len(token_ids), vocab); row i is the distribution after position i."""
        ...


def build_reference(
    source: LogitsSource,
    token_ids: list[int],
    path: Path,
    *,
    model_id: str,
    dataset_hash: str,
    k: int,
    window: int,
) -> ArtifactDigest:
    """Run `source` over `token_ids` in windows; write the top-k reference to `path`."""
    if not token_ids:
        raise DomainError(
            "reference_empty", "There are no tokens to build a reference from."
        )
    if k < 1 or window < 1:
        raise DomainError(
            "reference_invalid", "The reference k and window must be at least 1."
        )
    # shortcut: non-overlapping windows lose context at the start of each window;
    # the same window is stored in the meta so P3.2 compares both models on the
    # same split, upgrade when P3.2 shows it matters
    parts: list[TopK] = [
        top_k_with_residual(source.logits(token_ids[start : start + window]), k=k)
        for start in range(0, len(token_ids), window)
    ]
    meta = ReferenceMeta(
        model_id,
        dataset_hash,
        source.tokenizer_hash,
        k,
        window,
        dtype=getattr(source, "dtype", None),
    )
    ref = Reference(
        meta=meta,
        ids=np.concatenate([p.ids for p in parts]),
        probs=np.concatenate([p.probs for p in parts]),
        residual=np.concatenate([p.residual for p in parts]),
    )
    return write_reference(path, ref)
