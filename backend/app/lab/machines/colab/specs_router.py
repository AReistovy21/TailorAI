"""HTTP route for live Google Colab runtime specs and reachability (P11.8k)."""

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime

from flask import Blueprint, Flask, Response, current_app, jsonify
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ConflictError, ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.schemas import ApiModel
from app.db.core import get_core_session
from app.lab.machines.colab.client import HttpColabApi
from app.lab.machines.colab.errors import ColabAuthError, ColabError
from app.lab.machines.colab.oauth import service as oauth_service
from app.lab.machines.colab.oauth.service import ColabOAuthConfig, GoogleOAuthClient
from app.lab.machines.colab.oauth.token_provider import ColabTokenProvider
from app.lab.machines.colab.protocol import (
    ColabApi,
    RuntimeShape,
    RuntimeSpec,
    RuntimeVariant,
)

SPECS_MAX_ATTEMPTS: int = 3
SPECS_RETRY_SLEEP_S: float = 1.0
SPECS_TOTAL_BUDGET_S: float = 8.0
_SPECS_PER_ATTEMPT_TIMEOUT_S: float = 4.0

blueprint = Blueprint(
    "lab_colab_specs",
    __name__,
    url_prefix="/api/lab/machines/colab",
)

logger = logging.getLogger(__name__)


class ColabSpecResponse(ApiModel):
    """One runtime spec item matching `contracts/P11.8k-specs.openapi.json`."""

    variant: RuntimeVariant
    accelerator: str
    shape: RuntimeShape
    eligible: bool


class ColabSpecsResponse(ApiModel):
    """Response body of `GET /api/lab/machines/colab/specs`."""

    reachable: bool
    checked_at: datetime
    specs: list[ColabSpecResponse]


def register_colab_specs(app: Flask) -> None:
    """Register the Colab runtime specs route onto `app`."""
    app.register_blueprint(blueprint)


def _require_oauth_configured() -> tuple[ColabOAuthConfig, GoogleOAuthClient]:
    config: ColabOAuthConfig | None = current_app.extensions.get("colab_oauth_config")
    client: GoogleOAuthClient | None = current_app.extensions.get("colab_oauth_client")
    if config is None or client is None:
        raise ServiceUnavailableError(
            "colab_oauth_not_configured",
            "Google Colab OAuth is not configured on this server.",
        )
    return config, client


def _probe_specs_sync(
    api_builder: Callable[[float], ColabApi],
    *,
    clock: Callable[[], float],
    sleep: Callable[[float], None],
) -> tuple[bool, list[RuntimeSpec]]:
    """Probe `list_runtime_specs` up to 3 times (1 s apart, 8 s total budget)."""
    deadline = clock() + SPECS_TOTAL_BUDGET_S
    for attempt in range(SPECS_MAX_ATTEMPTS):
        remaining = deadline - clock()
        if remaining <= 0:
            break
        try:
            api = api_builder(remaining)
            specs = api.list_runtime_specs()
            return True, specs
        except ColabAuthError as err:
            if err.message == "not connected":
                raise
            logger.warning(
                "Colab specs probe auth failure (attempt %d/%d, %s)",
                attempt + 1,
                SPECS_MAX_ATTEMPTS,
                type(err).__name__,
            )
        except (ColabError, TimeoutError, OSError, ValueError) as err:
            logger.warning(
                "Colab specs probe failed (attempt %d/%d, %s)",
                attempt + 1,
                SPECS_MAX_ATTEMPTS,
                type(err).__name__,
            )
        except Exception as err:  # noqa: BLE001  # never return 5xx on Colab outage
            logger.warning(
                "Colab specs probe unexpected error (attempt %d/%d, %s)",
                attempt + 1,
                SPECS_MAX_ATTEMPTS,
                type(err).__name__,
            )
        if attempt + 1 < SPECS_MAX_ATTEMPTS:
            remaining = deadline - clock()
            if remaining <= 0:
                break
            sleep(min(SPECS_RETRY_SLEEP_S, remaining))
    return False, []


@blueprint.get("/specs")
@require_login
async def get_colab_specs() -> Response:
    """Return eligible Colab runtime specs with a live reachability check."""
    _config, oauth_client = _require_oauth_configured()
    user_id = current_user().user_id
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    sessions: async_sessionmaker[AsyncSession] = current_app.extensions[
        "core_sessionmaker"
    ]

    async with get_core_session() as session:
        connected = await oauth_service.is_colab_connected(session, cipher, user_id)
    if not connected:
        raise ConflictError(
            "colab_not_connected",
            "Google Colab is not connected for this account.",
        )

    token_provider = ColabTokenProvider(
        user_id=user_id,
        sessions=sessions,
        cipher=cipher,
        oauth_client=oauth_client,
    )
    clock: Callable[[], float] = (
        current_app.extensions.get("colab_specs_clock") or time.monotonic
    )
    sleep: Callable[[float], None] = (
        current_app.extensions.get("colab_specs_sleep") or time.sleep
    )
    api_factory: Callable[[Callable[[], str]], ColabApi] | None = (
        current_app.extensions.get("colab_api_factory")
    )

    def _make_api(remaining_s: float) -> ColabApi:
        if api_factory is not None:
            return api_factory(token_provider)
        return HttpColabApi(
            access_token_provider=token_provider,
            request_timeout_s=min(_SPECS_PER_ATTEMPT_TIMEOUT_S, max(0.5, remaining_s)),
            retry_sleep_s=0.0,
        )

    try:
        reachable, raw_specs = await asyncio.wait_for(
            asyncio.to_thread(
                _probe_specs_sync,
                _make_api,
                clock=clock,
                sleep=sleep,
            ),
            timeout=SPECS_TOTAL_BUDGET_S + 1.0,
        )
    except ColabAuthError as err:
        if err.message == "not connected":
            raise ConflictError(
                "colab_not_connected",
                "Google Colab is not connected for this account.",
            ) from None
        reachable, raw_specs = False, []
    except TimeoutError:
        logger.warning("Colab specs probe exceeded total budget")
        reachable, raw_specs = False, []

    items = (
        [
            ColabSpecResponse(
                variant=item.variant,
                accelerator=item.accelerator,
                shape=item.shape,
                eligible=item.is_eligible,
            )
            for item in raw_specs
        ]
        if reachable
        else []
    )
    body = ColabSpecsResponse(
        reachable=reachable,
        checked_at=datetime.now(UTC),
        specs=items,
    )
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response
