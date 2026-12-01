"""The real `compress`: AutoRound (SignRound) on a local model, exported as AWQ/GPTQ.

auto_round (with torch) and transformers come from optional extras, so they are
imported only inside the function.
"""

from app.core.errors import DomainError
from app.lab.quantization.gpu import release_gpu_memory
from app.lab.quantization.llmc.plugin import CompressRequest

_GROUP_SIZE = 128
_SAMPLES = 128
_SEQLEN = 512
# batch 1 with 8 accumulation steps: AutoRound's documented low-VRAM setting,
# same effective batch as its default of 8, so a small model fits a 6 GB GPU
_BATCH_SIZE = 1
_ACCUMULATE = 8


def compress_with_auto_round(request: CompressRequest) -> None:
    """Quantize `request.source` with AutoRound into `request.output`."""
    # auto_round ships no type hints and is absent without the `gpu` extra
    from auto_round import AutoRound  # type: ignore[import-not-found,import-untyped,unused-ignore]
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(request.source))
    text = request.dataset.read_text(encoding="utf-8")
    ids = tokenizer(text, return_tensors="pt").input_ids[0]
    # fixed-length windows: AutoRound drops any sample shorter than seqlen
    count = min(_SAMPLES, ids.numel() // _SEQLEN)
    if count == 0:
        raise DomainError(
            "calibration_too_short",
            f"The calibration text needs at least {_SEQLEN} tokens.",
        )
    samples = list(ids[: count * _SEQLEN].view(count, _SEQLEN).split(1))
    bits = request.variant.bits
    autoround = None
    try:
        autoround = AutoRound(
            # posix form: AutoRound names its export folder after the last "/" part, and
            # a Windows path with "\\" would send the export next to the source model
            request.source.as_posix(),
            tokenizer=tokenizer,
            scheme=f"W{bits}A16",
            bits=bits,
            group_size=_GROUP_SIZE,
            dataset=samples,
            nsamples=count,
            seqlen=_SEQLEN,
            batch_size=_BATCH_SIZE,
            gradient_accumulate_steps=_ACCUMULATE,
            low_gpu_mem_usage=True,  # offloads block inputs to CPU
            device_map=0,  # first CUDA GPU: the plugin declares hardware "cuda"
            trust_remote_code=False,  # a downloaded repo must not run its own code
        )
        autoround.quantize_and_save(str(request.output), format=request.variant.export)
    finally:
        del autoround  # drop the model before emptying the CUDA cache
        release_gpu_memory()
    # AutoRound always exports into one "<model>-w<bits>g<group>" subfolder: lift it
    (export,) = [p for p in request.output.iterdir() if p.is_dir()]
    for item in export.iterdir():
        item.rename(request.output / item.name)
    export.rmdir()
