_BYTES_PER_GIB: int = 1024**3


def bytes_to_gib(n_bytes: int) -> float:
    """Convert a non-negative byte count to gibibytes."""
    if n_bytes < 0:
        raise ValueError("n_bytes must be non-negative")
    return n_bytes / _BYTES_PER_GIB
