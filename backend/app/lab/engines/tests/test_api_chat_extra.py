"""P3.5b-4 extra cases: address corners and a reply without a model string."""

import pytest

from app.lab.engines.adapters.api_chat.endpoint import (
    ApiEndpointError,
    validate_api_base_url,
)
from app.lab.engines.adapters.api_chat.engine import ApiChatEngine
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.tests.test_api_chat import KEY, Fake, answer


@pytest.mark.parametrize(
    "url",
    [
        "https://[fc00::1]/v1",
        "https://[fd12:3456::1]/v1",
        "https://[fe80::1]/v1",
        "https://[::]/v1",
        "https://[ff02::1]/v1",
        "https://[::ffff:127.0.0.1]/v1",
        "https://[::ffff:10.0.0.1]/v1",
        "https://224.0.0.1/v1",
        "https://240.0.0.1/v1",
        "https://LOCALHOST/v1",
        "https://localhost./v1",
        "https://api.openai.com:99999/v1",
        "https://api.openai.com:-1/v1",
        "https://@api.openai.com/v1",
    ],
)
def test_more_addresses_are_refused(url: str) -> None:
    with pytest.raises(ApiEndpointError):
        validate_api_base_url(url)


def test_a_public_ipv6_literal_is_accepted() -> None:
    url = "https://[2606:4700:4700::1111]/v1"
    assert validate_api_base_url(url) == url


def test_a_reply_without_a_model_keeps_declared_model_none() -> None:
    body = answer("ok")
    del body["model"]
    fake = Fake(body=body)
    try:
        api = ApiChatEngine(fake.url, "m", KEY, url_check=lambda u: u)
        list(api.stream(GenerationRequest("x", 8, chat=True)))
        assert api.declared_model is None
    finally:
        fake.stop()


def test_the_repr_does_not_hold_the_key_even_with_a_custom_url_check() -> None:
    api = ApiChatEngine("https://api.openai.com/v1", "m", KEY, url_check=lambda u: u)
    assert KEY not in repr(api) and KEY not in str(api)
