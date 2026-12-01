"""P2.7 review: a quantization gives its GPU memory back when it ends."""

import pytest
import torch

from app.lab.quantization.gpu import release_gpu_memory


def test_release_gpu_memory_given_no_cuda_does_nothing() -> None:
    if torch.cuda.is_available():
        pytest.skip("this machine has CUDA: the next test covers it")
    release_gpu_memory()  # must not raise


def test_release_gpu_memory_returns_the_cached_vram() -> None:
    if not torch.cuda.is_available():
        pytest.skip("needs a CUDA GPU")
    tensor = torch.empty(64 * 1024 * 1024, dtype=torch.uint8, device="cuda")
    del tensor
    cached = torch.cuda.memory_reserved()  # torch keeps the freed block in its cache
    release_gpu_memory()
    # other tests may still hold tensors, so compare with the cache, not with zero
    assert torch.cuda.memory_reserved() < cached
