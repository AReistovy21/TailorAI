"""P2.10b: request schemas of inference profiles."""

import pytest
from pydantic import ValidationError

from app.lab.inference_profiles.schemas import (
    InferenceProfileCreate,
    InferenceProfileUpdate,
)


def test_create_given_only_name_and_engine_uses_defaults() -> None:
    data = InferenceProfileCreate.model_validate({"name": "a", "engine": "llama.cpp"})

    assert data.cuda_graphs is False and data.temperature is None


@pytest.mark.parametrize("missing", ["name", "engine"])
def test_create_given_a_missing_required_field_is_rejected(missing: str) -> None:
    body = {"name": "a", "engine": "llama.cpp"}
    del body[missing]
    with pytest.raises(ValidationError):
        InferenceProfileCreate.model_validate(body)


@pytest.mark.parametrize(
    "extra",
    [
        {"unknown": 1},
        {"temperature": 2.1},
        {"topP": 1.1},
        {"topK": -1},
        {"contextSize": 0},
        {"name": "   "},
    ],
)
def test_create_given_a_bad_value_or_unknown_field_is_rejected(
    extra: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        InferenceProfileCreate.model_validate(
            {"name": "a", "engine": "llama.cpp", **extra}
        )


def test_update_given_an_empty_body_is_rejected() -> None:
    with pytest.raises(ValidationError):
        InferenceProfileUpdate.model_validate({})
