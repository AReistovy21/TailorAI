"""P3.5b-4 review findings: key hygiene, hostile hosts, odd replies."""

import json

import pytest

from app.lab.engines.adapters.api_chat.endpoint import (
    ApiEndpointError,
    validate_api_base_url,
)
from app.lab.engines.adapters.api_chat.engine import ApiChatEngine, ApiChatError
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.tests.test_api_chat import Fake, answer

REQUEST = GenerationRequest("x", 8, chat=True)


@pytest.mark.parametrize(
    "key", ["sk-SECRET\n", "sk-SE\r\nCRET", "sk-sécret", "sk-日本", "", "sk-\x00x"]
)
def test_an_invalid_key_is_refused_without_showing_it(key: str) -> None:
    with pytest.raises(ApiChatError) as error:
        ApiChatEngine("https://api.openai.com/v1", "m", key)
    assert "SECRET" not in str(error.value) and "sk-" not in str(error.value)


@pytest.mark.parametrize(
    "url",
    [
        "https://ｌｏｃａｌｈｏｓｔ/v1",
        "https://127。0。0。1/v1",
        "https://１２７.0.0.1/v1",
        "https://2130706433/v1",
        "https://0x7f.0.0.1/v1",
        "https://127.1/v1",
        "https://0177.0.0.1/v1",
        "https://0/v1",
        "https://127.0.0.1./v1",
        "https://localhost.localdomain/v1",
        "https://app.localhost/v1",
        "https://api.openai.com:0/v1",
        "https://[::127.0.0.1]/v1",
        "https://[::10.0.0.1]/v1",
        "https://[64:ff9b::7f00:1]/v1",
        "https://[64:ff9b::a00:1]/v1",
    ],
)
def test_hostile_hosts_are_refused(url: str) -> None:
    with pytest.raises(ApiEndpointError):
        validate_api_base_url(url)


def test_a_fully_qualified_public_name_is_accepted() -> None:
    url = "https://api.openai.com./v1"
    assert validate_api_base_url(url) == url


def test_a_deeply_nested_reply_is_a_clean_error() -> None:
    body = b"[" * 100000 + b"]" * 100000
    fake = Fake(body=body)
    try:
        api = ApiChatEngine(fake.url, "m", "sk-x", url_check=lambda u: u)
        with pytest.raises(ApiChatError):
            list(api.stream(REQUEST))
    finally:
        fake.stop()


def test_a_redirect_with_valid_json_is_an_error() -> None:
    fake = Fake(status=302, body=answer("ok"))
    try:
        api = ApiChatEngine(fake.url, "m", "sk-x", url_check=lambda u: u)
        with pytest.raises(ApiChatError) as error:
            list(api.stream(REQUEST))
        assert "302" in str(error.value)
        assert api.declared_model is None
    finally:
        fake.stop()


def test_a_connection_error_does_not_chain_the_path() -> None:
    api = ApiChatEngine(
        "http://127.0.0.1:9/secret-path-123", "m", "sk-x", url_check=lambda u: u
    )
    with pytest.raises(ApiChatError) as error:
        list(api.stream(REQUEST))
    assert "secret-path-123" not in json.dumps(str(error.value))
    assert error.value.__cause__ is None or "secret-path" not in repr(
        error.value.__cause__
    )
