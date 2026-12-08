"""Shared API schema base and request parsing helpers."""

import uuid
from collections.abc import Mapping
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from pydantic.alias_generators import to_camel

from app.core.errors import RequestValidationError

# shortcut: a plain shape check, not RFC 5322; add email-validator if stricter
# checks are ever needed.
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]


class ApiModel(BaseModel):
    """Base for API schemas: camelCase JSON, snake_case Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class PageQuery(ApiModel):
    """`?limit=&offset=` of a paged list."""

    model_config = ConfigDict(extra="ignore")

    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


def parse[M: BaseModel](model: type[M], data: object, location: str) -> M:
    """Validate request input, reporting errors under `location`."""
    try:
        return model.model_validate(data)
    except ValidationError as error:
        raise RequestValidationError.from_pydantic(location, error) from error


def parse_query[M: BaseModel](model: type[M], args: Mapping[str, str]) -> M:
    """Validate query-string arguments."""
    return parse(model, dict(args), "query")


def parse_uuid(value: str, name: str) -> uuid.UUID:
    """Validate a UUID path parameter."""
    try:
        return uuid.UUID(value)
    except ValueError as error:
        detail: list[dict[str, list[str | int] | str]] = [
            {"loc": ["path", name], "msg": "Input should be a valid UUID"}
        ]
        raise RequestValidationError(detail) from error
