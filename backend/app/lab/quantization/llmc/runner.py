"""The real `compress`: AutoRound (SignRound) on a local model, exported as AWQ/GPTQ.

auto_round (with torch) and transformers come from optional extras, so they are
imported only inside the function.
"""

from pathlib import Path

from app.core.errors import DomainError
from app.lab.quantization.gpu import release_gpu_memory
from app.lab.quantization.llmc.calibration import (
    calibration_windows,
    read_calibration_text,
)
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
    text = read_calibration_text(request.dataset)
    ids = tokenizer(text, return_tensors="pt").input_ids[0]
    samples = calibration_windows(ids, _SAMPLES, _SEQLEN)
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
            nsamples=len(samples),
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
    lift_export(request.output)


def lift_export(output: Path) -> None:
    """Move the model folder AutoRound wrote inside `output` up into `output`.

    AutoRound exports into a "<model>-w<bits>g<group>" subfolder today; a model
    written straight into `output` is kept, and any other layout is refused.
    """
    if (output / "config.json").is_file():
        return
    exports = [p for p in output.iterdir() if (p / "config.json").is_file()]
    if len(exports) != 1:
        raise DomainError("quantization_failed", "The quantized model is not valid.")
    (export,) = exports
    for item in export.iterdir():
        item.rename(output / item.name)
    export.rmdir()
