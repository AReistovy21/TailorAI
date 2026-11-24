"""P2.1: immutable recipe with a canonical hash."""

import pytest
from pydantic import ValidationError

from app.lab.recipes.schema import Recipe


def make(**kw: object) -> Recipe:
    base: dict[str, object] = {
        "source_model": "org/model",
        "method": "gguf",
        "format": "Q4_K_M",
    }
    return Recipe(**{**base, **kw})  # type: ignore[arg-type]


def test_hash_given_same_content_is_equal() -> None:
    assert make().hash() == make().hash()


def test_hash_given_different_format_differs() -> None:
    assert make().hash() != make(format="Q8_0").hash()


def test_hash_ignores_key_order_of_tensor_overrides() -> None:
    a = make(tensor_overrides={"lm_head": 8, "embed": 6})
    b = make(tensor_overrides={"embed": 6, "lm_head": 8})
    assert a.hash() == b.hash()


def test_hash_is_sha256_hex() -> None:
    assert len(make().hash()) == 64


def test_recipe_is_immutable() -> None:
    with pytest.raises(ValidationError):
        make().format = "Q8_0"


def test_optional_fields_default_empty() -> None:
    r = make()
    assert r.tensor_overrides == {} and r.pre_transforms == ()


def test_pre_transforms_order_changes_hash() -> None:
    assert (
        make(pre_transforms=("a", "b")).hash() != make(pre_transforms=("b", "a")).hash()
    )


def test_unknown_field_rejected() -> None:
    with pytest.raises(ValidationError):
        make(bogus=1)


def test_bits_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        make(tensor_overrides={"lm_head": 99})
