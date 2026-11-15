"""In-memory Bloom filter for fast O(1) email pre-checks on login and signup."""

import hashlib
import math
from threading import Lock


class EmailBloomFilter:
    """Space-efficient probabilistic set with zero false negatives."""

    def __init__(self, capacity: int = 100_000, error_rate: float = 0.01) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if not 0 < error_rate < 1:
            raise ValueError("error_rate must be between 0 and 1")
        size = int(-capacity * math.log(error_rate) / (math.log(2) ** 2))
        self._num_bits = max(size, 64)
        self._num_hashes = max(1, round((self._num_bits / capacity) * math.log(2)))
        self._bits = bytearray((self._num_bits + 7) // 8)
        self._lock = Lock()

    @property
    def num_bits(self) -> int:
        return self._num_bits

    @property
    def num_hashes(self) -> int:
        return self._num_hashes

    def add(self, email: str) -> None:
        """Record an email (case-insensitive) in the filter."""
        positions = self._positions(email)
        with self._lock:
            for bit_idx in positions:
                self._bits[bit_idx >> 3] |= 1 << (bit_idx & 7)

    def might_contain(self, email: str) -> bool:
        """Return False if definitely absent; True if possibly present."""
        positions = self._positions(email)
        with self._lock:
            return all(
                (self._bits[bit_idx >> 3] & (1 << (bit_idx & 7))) != 0
                for bit_idx in positions
            )

    def clear(self) -> None:
        """Reset all bits to zero."""
        with self._lock:
            self._bits[:] = b"\x00" * len(self._bits)

    def _positions(self, email: str) -> tuple[int, ...]:
        normalized = email.strip().lower().encode("utf-8")
        digest = hashlib.blake2b(normalized, digest_size=16).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:], "big") | 1
        return tuple((h1 + i * h2) % self._num_bits for i in range(self._num_hashes))
