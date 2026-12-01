"""AutoRound quantizer plugins: SignRound weights packed in the AWQ or GPTQ layout.

The names say "AWQ format" and "GPTQ format" because only the layout is AWQ or GPTQ;
the algorithm is AutoRound's, and its quality is measured in P3, never assumed.
"""

import contextlib
import hashlib
import importlib.util
import json
import logging
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.datasets import dataset_hash
from app.lab.quantization.safetensors_header import is_regular_file, tensor_headers
from app.lab.recipes.schema import Recipe

logger = logging.getLogger(__name__)

# AutoRound runs on GPU 0: one run at a time, across every variant
_GPU_LOCK = threading.Lock()
# shortcut: fixed duration, scale it by model size once P3 measures real runs
_TYPICAL_SECONDS = 900


@dataclass(frozen=True)
class Variant:
    bits: int
    format: str  # "awq" or "gptq": the layout on disk and in quant_method

    @property
    def export(self) -> str:
        """AutoRound's export format name for this layout."""
        return f"auto_{self.format}"


@dataclass(frozen=True)
class CompressRequest:
    source: Path  # model folder with config.json, tokenizer and safetensors
    dataset: Path  # calibration text file
    output: Path  # must not exist yet; compress creates it
    variant: Variant


Compress = Callable[[CompressRequest], None]

_VARIANTS = (
    ("autoround-w4a16-awq", "AutoRound W4A16 (AWQ format)", Variant(4, "awq")),
    ("autoround-w4a16-gptq", "AutoRound W4A16 (GPTQ format)", Variant(4, "gptq")),
    ("autoround-w8a16-gptq", "AutoRound W8A16 (GPTQ format)", Variant(8, "gptq")),
)


class LlmcQuantizer:
    """One AutoRound variant: one method, one format, one bit width."""

    def __init__(
        self,
        method: str,
        label: str,
        variant: Variant,
        work_dir: Path,
        resolve_source: Callable[[str], Path],
        resolve_dataset: Callable[[str], Path],
        compress: Compress,
    ) -> None:
        self.metadata = PluginMetadata(
            method=method,
            label=label,
            formats=frozenset({variant.format}),
            calibration="required",
            hardware="cuda",
            typical_seconds=_TYPICAL_SECONDS,
            output="folder",
        )
        self._variant = variant
        self._work_dir = work_dir
        self._resolve_source = resolve_source
        self._resolve_dataset = resolve_dataset
        self._compress = compress

    def can_handle(self, recipe: Recipe) -> bool:
        return (
            recipe.method == self.metadata.method
            and recipe.format == self._variant.format
        )

    def estimate(self, recipe: Recipe) -> Estimate:
        source = self._resolve_source(recipe.source_model)
        shards = (p for p in source.glob("*.safetensors") if is_regular_file(p))
        weights = sum(p.stat().st_size for p in shards)
        return Estimate(
            size_bytes=weights * self._variant.bits // 16, seconds=_TYPICAL_SECONDS
        )

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        if not self.can_handle(recipe):
            raise DomainError(
                "quantizer_not_found", "The AutoRound quantizer cannot run this recipe."
            )
        if recipe.calibration_dataset is None:
            raise DomainError(
                "calibration_required", "This method needs a calibration dataset."
            )
        if job.is_cancelled():
            raise DomainError(
                "quantization_cancelled", "The quantization was cancelled."
            )
        source = self._resolve_source(recipe.source_model)
        dataset = self._resolve_dataset(recipe.calibration_dataset)
        # the dataset content is in the name: an edited file never reuses old weights
        key = hashlib.sha256(f"{recipe.hash()}{dataset_hash(dataset)}".encode())
        name = (
            f"{recipe.source_model.replace('/', '--')}"
            f".{key.hexdigest()[:12]}.{self.metadata.method}"
        )
        final = self._work_dir / name
        if final.is_dir() and self.verify(final):
            return final  # same recipe, same data: keep the folder already registered
        staging = self._work_dir / f"{name}.{job.job_id.hex[:8]}.partial"
        _remove_tree(staging)
        self._work_dir.mkdir(parents=True, exist_ok=True)
        job.set_progress(0, f"Running {self.metadata.label}")
        try:
            with _GPU_LOCK:
                if job.is_cancelled():  # cancelled while waiting for the GPU
                    raise DomainError(
                        "quantization_cancelled", "The quantization was cancelled."
                    )
                self._compress(CompressRequest(source, dataset, staging, self._variant))
            if job.is_cancelled():  # AutoRound cannot stop midway: drop its result
                raise DomainError(
                    "quantization_cancelled", "The quantization was cancelled."
                )
            if not self.verify(staging):
                raise DomainError(
                    "quantization_failed", "The quantized model is not valid."
                )
            if final.is_dir() and self.verify(final):
                _remove_tree(staging)  # another job promoted it while this one ran
                return final
            _remove_tree(final)
            staging.rename(final)
        except DomainError:
            _remove_tree(staging)
            raise
        except Exception:
            _remove_tree(staging)
            # the text may hold paths or tool output: logged here, never shown
            logger.exception("AutoRound quantization failed")
            raise DomainError(
                "quantization_failed", "The quantization failed."
            ) from None
        except BaseException:
            _remove_tree(staging)
            raise
        job.log(f"{self.metadata.label}: written {final.name}")
        return final

    def verify(self, artifact: Path) -> bool:
        """config.json names this variant and a shard header lists a packed qweight.

        Only headers are read, never tensors; a link or special file fails.
        """
        try:
            config_path = artifact / "config.json"
            if not is_regular_file(config_path):
                return False
            config = json.loads(config_path.read_text(encoding="utf-8"))
            quant = config["quantization_config"]
            if quant["quant_method"] != self._variant.format:
                return False
            if quant["bits"] != self._variant.bits:
                return False
            names = [
                name
                for shard in sorted(artifact.glob("*.safetensors"))
                for name in tensor_headers(shard)
            ]
            return any(name.endswith("qweight") for name in names)
        except (OSError, ValueError, KeyError, TypeError):
            return False


def _remove_tree(path: Path) -> None:
    with contextlib.suppress(OSError):  # a Windows-locked file must not hide the error
        shutil.rmtree(path)


def build_llmc_plugins(
    work_dir: Path,
    resolve_source: Callable[[str], Path],
    resolve_dataset: Callable[[str], Path],
    compress: Compress | None = None,
) -> list[LlmcQuantizer]:
    """The three AutoRound plugins; none when the `gpu` extra is not installed."""
    if compress is None:
        # find_spec, not import: importing auto_round would slow every app start
        if any(importlib.util.find_spec(m) is None for m in ("auto_round", "torch")):
            return []
        from app.lab.quantization.llmc.runner import compress_with_auto_round

        compress = compress_with_auto_round
    return [
        LlmcQuantizer(
            method,
            label,
            variant,
            work_dir,
            resolve_source,
            resolve_dataset,
            compress,
        )
        for method, label, variant in _VARIANTS
    ]
