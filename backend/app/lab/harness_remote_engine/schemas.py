"""API shapes of the Harness remote engine (`contracts/P12.11.openapi.json`)."""

from typing import Annotated

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel

POD_ID_PATTERN = r"^[a-z0-9]{1,64}$"
DEFAULT_PORT = 8000

PodId = Annotated[str, Field(pattern=POD_ID_PATTERN)]
Port = Annotated[int, Field(ge=1, le=65535)]


class RemoteEngineSave(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(
        extra="forbid", hide_input_in_errors=True
    )

    pod_id: PodId
    port: Port = DEFAULT_PORT
    model: str = Field(min_length=1, max_length=200)
    api_key: str | None = Field(default=None, min_length=1, max_length=500)


class RemoteEngineRead(ApiModel):
    configured: bool
    pod_id: str | None = None
    port: int | None = None
    model: str | None = None
    base_url: str | None = None
    has_api_key: bool = False
