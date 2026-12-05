"""API shape of model provider instances. The key is accepted, never returned."""

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.core.schemas import ApiModel
from app.lab.model_providers.drivers import DRIVER_URLS

Driver = Literal["openrouter", "openai", "anthropic", "gemini", "custom"]
Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
# ASCII printable without whitespace.
ApiKey = Annotated[
    str, StringConstraints(min_length=1, max_length=500, pattern=r"^[!-~]+$")
]
ModelName = Annotated[str, Field(min_length=1, max_length=200)]
Models = Annotated[list[ModelName], Field(max_length=50)]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(
        extra="forbid", hide_input_in_errors=True
    )


class ModelProviderCreate(_Strict):
    driver: Driver
    label: Label
    base_url: str | None = Field(default=None, max_length=300)
    api_key: ApiKey | None = None
    models: Models = Field(default_factory=list)

    @model_validator(mode="after")
    def _url_matches_driver(self) -> Self:
        if (DRIVER_URLS[self.driver] is None) != (self.base_url is not None):
            raise ValueError("baseUrl is required for custom and forbidden otherwise.")
        return self


class ModelProviderUpdate(_Strict):
    """Every field optional; read it with `model_dump(exclude_unset=True)`."""

    label: Label | None = None
    enabled: bool | None = None
    base_url: str | None = Field(default=None, max_length=300)
    api_key: ApiKey | None = None
    models: Models | None = None

    @model_validator(mode="after")
    def _something_to_change(self) -> Self:
        sent = self.model_fields_set
        if not sent:
            raise ValueError("Send at least one field.")
        if any(getattr(self, field) is None for field in sent):
            raise ValueError("Fields cannot be null.")
        return self


class ModelProviderRead(ApiModel):
    id: str
    driver: str
    label: str
    base_url: str
    enabled: bool
    has_secret: bool
    models: list[str]
    status: str
    checked_at: datetime | None
    created_at: datetime


class ModelProviderList(ApiModel):
    items: list[ModelProviderRead]
    total: int
