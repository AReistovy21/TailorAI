import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.core.settings import Settings
from app.lab.hf_connector.client import JsonObject, UrllibHubClient
from app.lab.hf_connector.errors import HubAccessError, HubError
from app.lab.hf_connector.service import sync_shortlist

FIXTURES = Path(__file__).parent / "fixtures"
TOKEN = "hf_SECRET_company_token_123"


def _load(name: str) -> JsonObject:
    data: JsonObject = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


class FakeHub:
    """Static stand-in for the Hub: records every model id it is asked about."""

    def __init__(
        self,
        configs: dict[str, str],
        errors: dict[str, Exception] | None = None,
        tokenizer: bool = True,
    ) -> None:
        self.configs = configs
        self.errors = errors or {}
        self.tokenizer = tokenizer
        self.requested: list[str] = []

    def model_info(self, model_id: str) -> JsonObject:
        self.requested.append(model_id)
        if model_id in self.errors:
            raise self.errors[model_id]
        return _load("model_info.json")

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        self.requested.append(model_id)
        if filename == "tokenizer_config.json":
            return _load(filename) if self.tokenizer else None
        return _load(self.configs[model_id])


def test_sync_given_gqa_config_without_head_dim_derives_it() -> None:
    hub = FakeHub({"org/llama-8b": "llama_config.json"})
    result = sync_shortlist(hub, ["org/llama-8b"])
    (model,) = result.models
    assert result.failures == []
    assert model.model_id == "org/llama-8b"
    assert model.num_hidden_layers == 32
    assert model.num_key_value_heads == 8
    assert model.head_dim == 128  # 4096 / 32
    assert model.max_position_embeddings == 131072


def test_sync_given_head_dim_in_config_keeps_it_over_derivation() -> None:
    hub = FakeHub({"org/gemma": "gemma_config.json"})
    (model,) = sync_shortlist(hub, ["org/gemma"]).models
    assert model.head_dim == 256  # not 2304 / 8 = 288
    assert model.num_key_value_heads == 4


def test_sync_given_no_kv_heads_falls_back_to_attention_heads() -> None:
    hub = FakeHub({"org/gpt": "mha_config.json"})
    (model,) = sync_shortlist(hub, ["org/gpt"]).models
    assert model.num_key_value_heads == 12
    assert model.head_dim == 64


def test_sync_extracts_repository_and_tokenizer_metadata() -> None:
    hub = FakeHub({"org/llama-8b": "llama_config.json"})
    (model,) = sync_shortlist(hub, ["org/llama-8b"]).models
    assert model.license == "llama3.1"
    assert model.weights_bytes == 16_000_000_000  # safetensors only, .pth ignored
    assert model.gated is True
    assert model.supports_tool_calling is True
    assert model.tokenizer_class == "PreTrainedTokenizerFast"
    assert model.tokenizer_model_max_length == 131072


def test_sync_given_no_tokenizer_config_reports_no_tool_calling() -> None:
    hub = FakeHub({"org/llama-8b": "llama_config.json"}, tokenizer=False)
    (model,) = sync_shortlist(hub, ["org/llama-8b"]).models
    assert model.supports_tool_calling is False
    assert model.tokenizer_class is None


def test_sync_only_requests_shortlisted_models() -> None:
    hub = FakeHub({"org/a": "llama_config.json", "org/other": "gemma_config.json"})
    sync_shortlist(hub, ["org/a"])
    assert set(hub.requested) == {"org/a"}


def test_sync_given_broken_config_fails_that_model_and_continues() -> None:
    hub = FakeHub({"org/bad": "broken_config.json", "org/ok": "llama_config.json"})
    result = sync_shortlist(hub, ["org/bad", "org/ok"])
    assert [m.model_id for m in result.models] == ["org/ok"]
    (failure,) = result.failures
    assert failure.model_id == "org/bad"
    assert failure.code == "invalid_config"
    assert "num_hidden_layers" in failure.message


def test_sync_given_gated_refusal_records_failure_without_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    refusal = HubAccessError(403)
    hub = FakeHub(
        {"org/ok": "llama_config.json"},
        errors={"org/gated": refusal},
    )
    with caplog.at_level(logging.DEBUG):
        result = sync_shortlist(hub, ["org/gated", "org/ok"])
    (failure,) = result.failures
    assert (failure.model_id, failure.code) == ("org/gated", "access_denied")
    assert [m.model_id for m in result.models] == ["org/ok"]
    assert TOKEN not in caplog.text and TOKEN not in repr(result)


def test_sync_given_unreachable_hub_fails_that_model_only() -> None:
    hub = FakeHub({"org/ok": "llama_config.json"}, errors={"org/down": HubError("x")})
    result = sync_shortlist(hub, ["org/down", "org/ok"])
    assert result.failures[0].code == "hub_error"
    assert len(result.models) == 1


class _Response:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def read(self) -> bytes:
        return self.body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_client_sends_token_only_as_authorization_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> _Response:
        seen.append(request)
        return _Response(b"{}")

    monkeypatch.setattr("app.lab.hf_connector.client._OPENER.open", fake_urlopen)
    UrllibHubClient(TOKEN).model_info("org/a")
    assert seen[0].get_header("Authorization") == f"Bearer {TOKEN}"
    assert TOKEN not in seen[0].full_url


@pytest.mark.parametrize("status", [401, 403])
def test_client_given_refusal_raises_access_error_without_token(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    def refuse(request: urllib.request.Request, timeout: float) -> _Response:
        raise urllib.error.HTTPError(request.full_url, status, "no", {}, None)  # type: ignore[arg-type] # no headers/body needed

    monkeypatch.setattr("app.lab.hf_connector.client._OPENER.open", refuse)
    with pytest.raises(HubAccessError) as raised:
        UrllibHubClient(TOKEN).model_info("org/gated")
    assert TOKEN not in str(raised.value) and TOKEN not in repr(raised.value)


def test_client_given_missing_file_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(request: urllib.request.Request, timeout: float) -> _Response:
        raise urllib.error.HTTPError(request.full_url, 404, "nf", {}, None)  # type: ignore[arg-type] # no headers/body needed

    monkeypatch.setattr("app.lab.hf_connector.client._OPENER.open", missing)
    client = UrllibHubClient(TOKEN)
    assert client.get_json_file("org/a", "tokenizer_config.json") is None


def test_settings_hf_token_is_read_from_env_and_hidden_from_repr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SUITE_DATABASE_URL", "postgresql+asyncpg://u:p@localhost/db")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("ALLOWED_ORIGIN", "http://localhost:5173")
    monkeypatch.setenv("HF_TOKEN", TOKEN)
    settings = Settings.from_env()
    assert settings.hf_token == TOKEN
    assert TOKEN not in repr(settings)
