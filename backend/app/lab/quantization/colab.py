"""Quantization of a public Hugging Face model on a Google Colab runtime (P11.8k)."""

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import DomainError, UnprocessableError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.lab.machines.colab.client import HttpColabApi
from app.lab.machines.colab.protocol import ColabApi
from app.lab.machines.colab.runner import ColabQuantizeRunner, QuantizeSpec
from app.lab.machines.colab.runner.spec import Accelerator
from app.lab.quantization.schemas import QuantizationOption
from app.lab.quantization.service import register_artifact
from app.lab.recipes.schema import Recipe

logger = logging.getLogger(__name__)

_GGUF_MAGIC = b"GGUF"
_COLAB_FORMATS = ("Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0")
_COLAB_TYPICAL_SECONDS = 900  # about 16 minutes for a small model, measured on Colab


def colab_options() -> list[QuantizationOption]:
    """What Colab can quantize: plain GGUF, whatever is installed on this machine."""
    return [
        QuantizationOption(
            method="gguf",
            label="GGUF",
            output="file",
            format=format_,
            enabled=True,
            blocked_reason=None,
            calibration="none",
            typical_seconds=_COLAB_TYPICAL_SECONDS,
        )
        for format_ in _COLAB_FORMATS
    ]


def colab_spec(recipe: Recipe, accelerator: Accelerator | None) -> QuantizeSpec:
    """The Colab job of a recipe; 422 when Colab cannot run it."""
    if (
        recipe.method != "gguf"
        or recipe.calibration_dataset is not None
        or recipe.tensor_overrides
    ):
        raise UnprocessableError(
            "recipe_not_supported_on_colab",
            "Colab runs plain GGUF quantization, no calibration or overrides.",
        )
    try:
        return QuantizeSpec(
            hf_repo=recipe.source_model,
            quant_type=recipe.format,  # type: ignore[arg-type]  # validated by pydantic
            accelerator=accelerator,
        )
    except ValueError:
        raise UnprocessableError(
            "recipe_not_supported_on_colab",
            "Colab needs a public Hugging Face repo id and a format "
            "among Q4_K_M, Q5_K_M, Q6_K, Q8_0.",
        ) from None


def _is_gguf(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(4) == _GGUF_MAGIC


def colab_quantization_handler(
    maker: async_sessionmaker[AsyncSession],
    api: ColabApi,
    data_dir: Path,
    owner_id: UUID,
    recipe: Recipe,
    spec: QuantizeSpec,
) -> JobHandler:
    async def register(path: Path) -> None:
        async with maker() as session:
            await register_artifact(session, data_dir, owner_id, recipe, path, _is_gguf)

    def handler(ctx: JobContext) -> None:
        runner = ColabQuantizeRunner(
            api, ctx.log, ctx.is_cancelled, data_dir / "artifacts"
        )
        try:
            result = runner.run(spec)
            asyncio.run(register(result.path))
        except DomainError as error:
            raise JobFailure(error.code, error.message) from None
        except Exception:  # the text may hold tokens or paths: log only
            logger.exception("Colab quantization job failed")
            raise JobFailure(
                "quantization_failed", "The quantization failed."
            ) from None

    return handler


def build_colab_api(token_provider: Callable[[], str]) -> ColabApi:
    return HttpColabApi(access_token_provider=token_provider)
