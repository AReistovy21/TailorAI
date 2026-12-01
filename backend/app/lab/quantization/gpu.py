"""Give GPU memory back after a job that ran in this process."""

import gc


def release_gpu_memory() -> None:
    """Collect garbage and empty torch's CUDA cache; a no-op without torch or CUDA."""
    gc.collect()
    try:
        import torch
    except ImportError:  # torch is an optional extra
        return
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
