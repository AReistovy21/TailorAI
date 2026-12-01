"""Hash of a tokenizer vocabulary, so two models are compared only on the same ids."""

import hashlib
import json
from collections.abc import Mapping


def tokenizer_hash(vocab: Mapping[str, int]) -> str:
    """SHA-256 of the canonical JSON of the (token, id) pairs sorted by id."""
    pairs = sorted(vocab.items(), key=lambda pair: (pair[1], pair[0]))
    canonical = json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
