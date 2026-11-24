"""Triton kernels of the VRAM bandwidth benchmark (P1.28): block copy and triad."""

import torch
import triton
import triton.language as tl

BLOCK: int = (
    4096  # elements per program; 1024-16384 all measure the same on an RTX 3060 Laptop
)


@triton.jit  # type: ignore[untyped-decorator]  # triton has no type hints
def _copy_kernel(source, target, n, BLOCK: tl.constexpr):  # type: ignore[no-untyped-def]
    offsets = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    mask = offsets < n
    tl.store(target + offsets, tl.load(source + offsets, mask=mask), mask=mask)


@triton.jit  # type: ignore[untyped-decorator]  # triton has no type hints
def _triad_kernel(a, b, c, scalar, n, BLOCK: tl.constexpr):  # type: ignore[no-untyped-def]
    offsets = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    mask = offsets < n
    tl.store(
        a + offsets,
        tl.load(b + offsets, mask=mask) + scalar * tl.load(c + offsets, mask=mask),
        mask=mask,
    )


def copy(source: torch.Tensor, target: torch.Tensor) -> None:
    """target = source; reads and writes every element once."""
    n = source.numel()
    _copy_kernel[(triton.cdiv(n, BLOCK),)](source, target, n, BLOCK=BLOCK)


def triad(a: torch.Tensor, b: torch.Tensor, c: torch.Tensor, scalar: float) -> None:
    """a = b + scalar * c; reads two buffers and writes one."""
    n = a.numel()
    _triad_kernel[(triton.cdiv(n, BLOCK),)](a, b, c, scalar, n, BLOCK=BLOCK)
