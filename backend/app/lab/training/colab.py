"""LoRA / QLoRA training of a public Hugging Face model on Google Colab (P11.10c)."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ServiceUnavailableError, UnprocessableError
from app.core.hf_token.crypto import TokenCipher
from app.core.jobs.runner import JobContext
from app.lab.machines.colab.client import HttpColabApi
from app.lab.machines.colab.oauth import service as oauth_service
from app.lab.machines.colab.oauth.service import GoogleOAuthClient
from app.lab.machines.colab.oauth.token_provider import ColabTokenProvider
from app.lab.machines.colab.protocol import ColabApi
from app.lab.machines.colab.train.runner import ColabTrainRunner
from app.lab.machines.colab.train.script import (
    ProgressEvent,
    parse_elapsed_line,
    parse_progress_line,
)
from app.lab.machines.colab.train.spec import TrainMethod as ColabTrainMethod
from app.lab.machines.colab.train.spec import TrainSpec as ColabTrainSpec
from app.lab.training.schemas import TrainingCreate
from app.lab.training.trainer import TrainOutcome

type ColabApiFactory = Callable[[Callable[[], str]], ColabApi]


@dataclass(frozen=True)
class ColabTrainingDeps:
    """Colab connection check and API builder injected from the route layer."""

    is_connected: Callable[[], Awaitable[bool]]
    build_api: Callable[[], ColabApi]


def build_colab_api(token_provider: Callable[[], str]) -> ColabApi:
    """Default ColabApi constructor backed by `HttpColabApi`."""
    return HttpColabApi(access_token_provider=token_provider)


def colab_deps(extensions: Mapping[str, object], owner_id: UUID) -> ColabTrainingDeps:
    """Build per-request Colab dependencies from Flask app extensions."""
    core_sessions = cast(
        async_sessionmaker[AsyncSession], extensions["core_sessionmaker"]
    )
    cipher = cast(TokenCipher | None, extensions.get("hf_token_cipher"))

    async def _is_connected() -> bool:
        async with core_sessions() as session:
            return await oauth_service.is_colab_connected(session, cipher, owner_id)

    def _build_api() -> ColabApi:
        config = extensions.get("colab_oauth_config")
        oauth_client = extensions.get("colab_oauth_client")
        if config is None or oauth_client is None:
            raise ServiceUnavailableError(
                "colab_oauth_not_configured",
                "Google Colab OAuth is not configured on this server.",
            )
        provider = ColabTokenProvider(
            user_id=owner_id,
            sessions=core_sessions,
            cipher=cipher,
            oauth_client=cast(GoogleOAuthClient, oauth_client),
        )
        factory = cast(
            ColabApiFactory, extensions.get("colab_api_factory") or build_colab_api
        )
        return factory(provider)

    return ColabTrainingDeps(is_connected=_is_connected, build_api=_build_api)


def colab_train_spec(data: TrainingCreate, dataset_filename: str) -> ColabTrainSpec:
    """Build the validated Colab `TrainSpec` from `TrainingCreate`, or raise 422."""
    method: ColabTrainMethod = "qlora" if data.method == "qlora" else "lora"
    try:
        return ColabTrainSpec(
            hf_repo=data.base_model,
            method=method,
            rank=data.rank,
            alpha=data.alpha,
            learning_rate=data.learning_rate,
            epochs=data.epochs,
            batch_size=data.batch_size,
            max_seq_length=data.max_seq_length,
            max_steps=data.max_steps,
            seed=data.seed,
            accelerator=data.accelerator,
            dataset_filename=dataset_filename,
        )
    except ValueError:
        raise UnprocessableError(
            "base_model_not_supported_on_colab",
            "Colab training requires a public Hugging Face repo id (<owner>/<repo>).",
        ) from None


def colab_train_executor(
    api: ColabApi,
    spec: ColabTrainSpec,
    dataset_path: Path,
    output_dir: Path,
) -> Callable[[JobContext], TrainOutcome]:
    """Build the sync executor invoked inside the shared training run handler."""

    def _execute(ctx: JobContext) -> TrainOutcome:
        def _on_log(line: str) -> None:
            # Progress and raw ELAPSED lines are re-emitted in canonical JSON form.
            if parse_progress_line(line) is not None:
                return
            if parse_elapsed_line(line) is not None:
                return
            ctx.log(line)

        def _on_progress(event: ProgressEvent) -> None:
            ctx.log(
                json.dumps(
                    {
                        "step": event.step,
                        "totalSteps": event.max_steps,
                        "loss": event.loss,
                        "learningRate": spec.learning_rate,
                    }
                )
            )
            if event.max_steps > 0:
                percent = min(99, event.step * 100 // event.max_steps)
                ctx.set_progress(percent, f"Step {event.step}/{event.max_steps}")

        def _on_elapsed(seconds: float) -> None:
            ctx.log(json.dumps({"elapsed": int(seconds)}))

        runner = ColabTrainRunner(
            api,
            _on_log,
            ctx.is_cancelled,
            output_dir,
            on_progress=_on_progress,
            on_elapsed=_on_elapsed,
        )
        result = runner.run(spec, dataset_path)
        return TrainOutcome(steps=result.steps, final_loss=result.final_loss)

    return _execute
