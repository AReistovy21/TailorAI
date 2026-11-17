"""Bandwidth implied by a real inference run."""

BYTES_PER_GB: float = 1e9
# Share of the peak bandwidth that decoding really reaches (roofline in ROADMAP P1).
BANDWIDTH_EFFICIENCY: float = 0.80


def bandwidth_from_throughput(tokens_per_s: float, model_bytes: int) -> float:
    """Peak bandwidth implied by a real run: each token reads the weights once."""
    return tokens_per_s * model_bytes / BYTES_PER_GB / BANDWIDTH_EFFICIENCY


def refine(previous: float | None, measured: float) -> float:
    """Average a new measurement with the stored one."""
    # shortcut: plain mean of the last two; use a weighted history if runs vary a lot.
    return measured if previous is None else (previous + measured) / 2
