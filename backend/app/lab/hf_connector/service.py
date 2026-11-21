"""Reads the curated shortlist from the Hub and extracts the KV Cache parameters."""

import logging
from collections.abc import Sequence

from app.lab.hf_connector.client import HubClient, JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError
from app.lab.hf_connector.schemas import ModelMetadata, SyncFailure, SyncResult

logger = logging.getLogger(__name__)

# Weight formats in order of preference; counting one avoids double-counting copies.
WEIGHT_EXTENSIONS = (".safetensors", ".gguf", ".bin")


class InvalidConfigError(Exception):
    pass


def sync_shortlist(client: HubClient, shortlist: Sequence[str]) -> SyncResult:
    """Fetch the shortlisted models only; one failure never stops the rest."""
    models: list[ModelMetadata] = []
    failures: list[SyncFailure] = []
    for model_id in shortlist:
        try:
            models.append(read_model(client, model_id))
        except HubAccessError:
            failures.append(_fail(model_id, "access_denied", "Hub refused access"))
        except HubError as error:
            failures.append(_fail(model_id, "hub_error", str(error)))
        except InvalidConfigError as error:
            failures.append(_fail(model_id, "invalid_config", str(error)))
    return SyncResult(models=models, failures=failures)


def _fail(model_id: str, code: str, message: str) -> SyncFailure:
    logger.warning("Hub sync failed for %s: %s", model_id, code)
    return SyncFailure(model_id=model_id, code=code, message=message)


def read_model(
    client: HubClient,
    model_id: str,
    *,
    info: JsonObject | None = None,
    config: JsonObject | None = None,
) -> ModelMetadata:
    """Pass `info` and `config` when the caller already fetched them."""
    if info is None:
        info = client.model_info(model_id)
    if config is None:
        config = client.get_json_file(model_id, "config.json")
    if config is None:
        raise InvalidConfigError("config.json not found")
    tokenizer = client.get_json_file(model_id, "tokenizer_config.json") or {}

    layers = _positive_int(config, "num_hidden_layers")
    max_position = _positive_int(config, "max_position_embeddings")
    heads = _optional_int(config, "num_attention_heads")
    head_dim = _optional_int(config, "head_dim")
    if head_dim is None:
        hidden_size = _positive_int(config, "hidden_size")
        if heads is None:
            raise InvalidConfigError("missing or invalid field: num_attention_heads")
        head_dim = hidden_size // heads
    kv_heads = _optional_int(config, "num_key_value_heads") or heads
    if kv_heads is None:
        raise InvalidConfigError("missing or invalid field: num_key_value_heads")

    tokenizer_max = tokenizer.get("model_max_length")
    tokenizer_class = tokenizer.get("tokenizer_class")
    return ModelMetadata(
        model_id=model_id,
        num_hidden_layers=layers,
        num_key_value_heads=kv_heads,
        head_dim=head_dim,
        max_position_embeddings=max_position,
        weights_bytes=_weights_bytes(info),
        license=license_of(info),
        gated=info.get("gated") not in (False, None),
        supports_tool_calling=_supports_tools(tokenizer.get("chat_template")),
        tokenizer_class=tokenizer_class if isinstance(tokenizer_class, str) else None,
        tokenizer_model_max_length=(
            tokenizer_max if isinstance(tokenizer_max, int) else None
        ),
    )


def _optional_int(config: JsonObject, key: str) -> int | None:
    """A positive int, None when absent; a present but invalid value is an error."""
    if key not in config:
        return None
    return _positive_int(config, key)


def _positive_int(config: JsonObject, key: str) -> int:
    value = config.get(key)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    raise InvalidConfigError(f"missing or invalid field: {key}")


def _weights_bytes(info: JsonObject) -> int:
    siblings = [s for s in _list(info.get("siblings")) if isinstance(s, dict)]
    for extension in WEIGHT_EXTENSIONS:
        total = sum(
            size
            for s in siblings
            if str(s.get("rfilename", "")).endswith(extension)
            and isinstance(size := s.get("size"), int)
        )
        if total:
            return total
    return 0


def license_of(info: JsonObject) -> str | None:
    card = info.get("cardData")
    if isinstance(card, dict) and isinstance(card.get("license"), str):
        return str(card["license"])
    for tag in _list(info.get("tags")):
        if isinstance(tag, str) and tag.startswith("license:"):
            return tag.removeprefix("license:")
    return None


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _supports_tools(chat_template: object) -> bool:
    """A chat template that renders `tools` is how Hub models advertise tool calling."""
    if isinstance(chat_template, list):
        return any(
            _supports_tools(t.get("template"))
            for t in chat_template
            if isinstance(t, dict)
        )
    return isinstance(chat_template, str) and "tools" in chat_template
