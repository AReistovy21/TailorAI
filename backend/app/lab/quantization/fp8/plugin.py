"""FP8 quantizer plugin: cast linear weights to float8_e4m3fn with a per-tensor scale.

The output is a safetensors folder vLLM loads (`quant_method: fp8`, a `<name>_scale`
per quantized weight). torch and safetensors are optional: they are imported only
here and in `build_fp8_plugin`, so the app starts without them.
"""

import contextlib
import fnmatch
import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.safetensors_header import is_regular_file, tensor_headers
from app.lab.recipes.schema import Recipe

if TYPE_CHECKING:
    import torch

logger = logging.getLogger(__name__)

_TYPICAL_SECONDS = 120
_FP8_MAX = 448.0  # largest finite float8_e4m3fn
_FP8_DTYPE = "F8_E4M3"  # its name in a safetensors header
_INDEX = "model.safetensors.index.json"
_KEEP_FULL = ("embed", "lm_head", "norm")
_COPIED = (
    "tokenizer*.json",
    "special_tokens_map.json",
    "generation_config.json",
    "*.model",
    "chat_template*",
)
_QUANT_CONFIG = {"quant_method": "fp8", "activation_scheme": "dynamic"}


class Fp8Quantizer:
    metadata = PluginMetadata(
        method="fp8",
        label="FP8",
        formats=frozenset({"fp8"}),
        calibration="none",
        hardware="cpu",
        typical_seconds=_TYPICAL_SECONDS,
        output="folder",
    )

    def __init__(self, work_dir: Path, resolve_source: Callable[[str], Path]) -> None:
        self._work_dir = work_dir
        self._resolve_source = resolve_source

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.method == "fp8" and recipe.format == "fp8"

    def estimate(self, recipe: Recipe) -> Estimate:
        source = self._resolve_source(recipe.source_model)
        weights = sum(f.stat().st_size for f in _shards(_source_files(source)))
        # shortcut: fixed duration, scale it by size once P3 measures real runs
        return Estimate(size_bytes=weights // 2, seconds=_TYPICAL_SECONDS)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        if not self.can_handle(recipe):
            raise DomainError(
                "quantizer_not_found", "The FP8 quantizer cannot run this recipe."
            )
        source = self._resolve_source(recipe.source_model)
        files = _source_files(source)
        shards = _shards(files)
        if not shards or "config.json" not in files:
            raise DomainError(
                "source_invalid", "The model has no config.json or safetensors files."
            )
        name = f"{recipe.source_model.replace('/', '--')}.{recipe.hash()[:12]}.fp8"
        final = self._work_dir / name
        # built aside, so a failed run never touches a folder already registered
        staging = self._work_dir / f"{name}.{job.job_id.hex[:8]}.partial"
        _remove_tree(staging)
        staging.mkdir(parents=True)
        try:
            if final.is_dir() and self.verify(final):
                _remove_tree(staging)  # same recipe, same bytes: keep the one in use
                return final
            _write_model(files, shards, staging, job)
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
            logger.exception("FP8 quantization failed")
            raise DomainError(
                "quantization_failed", "The quantization failed."
            ) from None
        except BaseException:
            _remove_tree(staging)
            raise
        return final

    def verify(self, artifact: Path) -> bool:
        try:
            config = json.loads((artifact / "config.json").read_text(encoding="utf-8"))
            if config["quantization_config"]["quant_method"] != "fp8":
                return False
            return any(_has_fp8(s) for s in sorted(artifact.glob("*.safetensors")))
        except (OSError, ValueError, KeyError, TypeError):
            return False


def _source_files(source: Path) -> dict[str, Path]:
    """Top-level regular files of `source`; links and anything outside are skipped."""
    root = source.resolve()
    return {
        p.name: p
        for p in sorted(source.iterdir())
        if is_regular_file(p) and p.resolve().is_relative_to(root)
    }


def _shards(files: dict[str, Path]) -> list[Path]:
    return [p for name, p in files.items() if name.endswith(".safetensors")]


def _write_model(
    files: dict[str, Path], shards: list[Path], out: Path, job: JobContext
) -> None:
    config = _json_object(files["config.json"])
    index = _json_object(files[_INDEX]) if _INDEX in files else None
    weight_map = index.get("weight_map") if index is not None else None
    if index is not None and not isinstance(weight_map, dict):
        raise DomainError("source_invalid", "The weight index is not valid.")
    scales: dict[str, str] = {}
    for done, shard in enumerate(shards):
        job.set_progress(done * 99 // len(shards), "Casting weights to FP8")
        added = _convert_shard(shard, out / shard.name, job)
        scales |= {key: shard.name for key in added}
        job.log(f"Cast {shard.name}: {len(added)} weights to FP8")
    for name, path in files.items():
        if any(fnmatch.fnmatch(name, pattern) for pattern in _COPIED):
            shutil.copyfile(path, out / name)
    config["quantization_config"] = _QUANT_CONFIG
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    if isinstance(weight_map, dict):
        weight_map |= scales
        (out / _INDEX).write_text(json.dumps(index, indent=2), encoding="utf-8")


def _json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:  # bad JSON or bad UTF-8
        value = None
    if not isinstance(value, dict):
        raise DomainError("source_invalid", f"{path.name} is not a JSON object.")
    return value


def _convert_shard(src: Path, dst: Path, job: JobContext) -> list[str]:
    """Write `src` to `dst` with its linear weights in FP8; return the scale keys."""
    from safetensors import safe_open
    from safetensors.torch import save_file

    tensors: dict[str, torch.Tensor] = {}
    added: list[str] = []
    with safe_open(str(src), framework="pt") as f:
        metadata = f.metadata()
        for key in f.keys():  # noqa: SIM118  # safe_open has no __iter__
            if job.is_cancelled():
                raise DomainError(
                    "quantization_cancelled", "The quantization was cancelled."
                )
            tensor = f.get_tensor(key)
            if _quantizable(key, tensor):
                tensors[key], tensors[f"{key}_scale"] = _to_fp8(tensor)
                added.append(f"{key}_scale")
            else:
                tensors[key] = tensor
    save_file(tensors, str(dst), metadata=metadata)
    return added


def _quantizable(name: str, tensor: "torch.Tensor") -> bool:
    return (
        name.endswith(".weight")
        and tensor.dim() == 2
        and tensor.numel() > 0  # an empty matrix has no scale: kept as it is
        and tensor.is_floating_point()
        and not any(part in name for part in _KEEP_FULL)
    )


def _to_fp8(tensor: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
    import torch

    weight = tensor.float()
    amax = weight.abs().max().item()
    scale = amax / _FP8_MAX if amax > 0 else 1.0
    fp8 = (weight / scale).clamp(-_FP8_MAX, _FP8_MAX).to(torch.float8_e4m3fn)
    return fp8, torch.tensor(scale, dtype=torch.float32)


def _has_fp8(path: Path) -> bool:
    """True when the safetensors header lists an F8_E4M3 tensor; tensors not read."""
    return any(
        isinstance(entry, dict) and entry.get("dtype") == _FP8_DTYPE
        for entry in tensor_headers(path).values()
    )


def _remove_tree(path: Path) -> None:
    with contextlib.suppress(OSError):  # a Windows-locked file must not hide the error
        shutil.rmtree(path)


def build_fp8_plugin(
    work_dir: Path, resolve_source: Callable[[str], Path]
) -> Fp8Quantizer | None:
    """The plugin when torch and safetensors can be imported, else None."""
    try:
        import safetensors  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return None
    return Fp8Quantizer(work_dir, resolve_source)
