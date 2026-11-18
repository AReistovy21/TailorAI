"""P1.8: GET /api/lab/first-start/models with a fake Hub and a fake machine."""

import uuid
from collections.abc import Sequence
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore
from app.lab.hf_connector.client import JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError
from conftest import FakeSessionStore

GIB = 1024**3
URL = "/api/lab/first-start/models"
# 32 layers, 8 KV heads, head_dim 128: KV at context 4096, 16 bit = 536_870_912.
CONFIG: JsonObject = {
    "num_hidden_layers": 32,
    "num_attention_heads": 32,
    "num_key_value_heads": 8,
    "hidden_size": 4096,
    "intermediate_size": 14336,
    "max_position_embeddings": 8192,
}


def _gguf(size: int) -> JsonObject:
    return {
        "gated": False,
        "tags": ["license:mit"],
        "siblings": [{"rfilename": "m-Q4_K_M.gguf", "size": size}],
    }


class FakeHub:
    """Search hits plus per-model info; a model maps to info, or to an error."""

    def __init__(
        self,
        models: dict[str, JsonObject | Exception],
        search_error: Exception | None = None,
    ) -> None:
        self.models, self.search_error = models, search_error
        self.search_limits: list[int] = []

    def search_models(
        self,
        *,
        pipeline_tag: str | None,
        tags: Sequence[str],
        search: str | None,
        limit: int,
    ) -> list[JsonObject]:
        self.search_limits.append(limit)
        if self.search_error:
            raise self.search_error
        return [
            {"id": model_id, "downloads": 10, "likes": 1} for model_id in self.models
        ]

    def model_info(self, model_id: str) -> JsonObject:
        value = self.models[model_id]
        if isinstance(value, Exception):
            raise value
        return value

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        if filename != "config.json" or model_id == "org/noconfig":
            return None
        return CONFIG


class FakeProbe:
    def read(self) -> Hardware:
        return Hardware(
            os="Windows",
            os_version="11",
            cpu_count=8,
            ram_total_bytes=64 * GIB,
            disk_free_bytes=500_000_000_000,
            gpus=[Gpu(name="RTX 3090", vram_total_mb=24576, vram_free_mb=24576)],
        )


def _setup(
    app: Flask,
    client: FlaskClient,
    store: FakeSessionStore,
    tmp_path: Path,
    hub: FakeHub,
) -> None:
    app.extensions["lab_hub_client"] = hub
    app.extensions["lab_hardware_probe"] = FakeProbe()
    app.extensions["lab_profile_store"] = ProfileStore(tmp_path)
    app.extensions["lab_gpu_bandwidth"] = {"RTX 3090": 936.0}
    client.set_cookie(SESSION_COOKIE, create_session(store, uuid.uuid4()))


def _mixed_hub() -> FakeHub:
    return FakeHub(
        {
            "org/small": _gguf(5_000_000_000),  # fits the 24 GiB GPU
            "org/medium": _gguf(40_000_000_000),  # needs RAM too: hybrid
            "org/huge": _gguf(200_000_000_000),  # more than GPU + RAM: too big
            "org/noconfig": _gguf(5_000_000_000),  # no config.json: cannot be judged
            "org/gated": HubAccessError(403),  # no access: cannot be judged
        }
    )


def test_list_runnable_given_mixed_models_keeps_only_the_ones_that_run(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    response = client.get(f"{URL}?family=llm")

    assert response.status_code == 200
    body = response.get_json()
    assert [m["id"] for m in body["items"]] == ["org/small", "org/medium"]
    assert (body["total"], body["scanned"], body["skipped"]) == (2, 5, 2)


def test_list_runnable_given_a_small_model_returns_catalog_fields_and_the_estimate(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    first = client.get(f"{URL}?family=llm").get_json()["items"][0]

    assert first["family"] == "llm"
    assert first["license"] == "mit"
    assert first["gated"] is False
    assert first["weightFile"] == "m-Q4_K_M.gguf"
    assert first["fit"] == {
        "verdict": "all_gpu",
        "estimated": True,
        "weightBytes": 5_000_000_000,
        "kvCacheBytes": 536_870_912,
        "overheadBytes": GIB,
        "requiredBytes": 6_610_612_736,
        "gpuLayers": 32,
        "totalLayers": 32,
        "tokensPerSecond": 187.2,  # 936e9 / 5e9
        "diskOk": True,
        "context": 4096,
        "kvBits": 16,
        "reason": None,
    }


def test_list_runnable_given_a_model_that_needs_ram_marks_it_hybrid(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    items = client.get(f"{URL}?family=llm").get_json()["items"]

    assert items[1]["fit"]["verdict"] == "hybrid"
    assert 0 < items[1]["fit"]["gpuLayers"] < 32


def test_list_runnable_given_context_and_kv_bits_uses_them(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    fit = client.get(f"{URL}?family=llm&context=8192&kvBits=8").get_json()["items"][0][
        "fit"
    ]

    assert (fit["context"], fit["kvBits"]) == (8192, 8)
    assert fit["kvCacheBytes"] == 536_870_912  # 2 * 32 * 8 * 128 * 8192 * 1


def test_list_runnable_asks_the_hub_for_offset_plus_limit(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    hub = _mixed_hub()
    _setup(app, client, session_store, tmp_path, hub)

    client.get(f"{URL}?family=llm")
    client.get(f"{URL}?family=llm&limit=5&offset=10")

    assert hub.search_limits == [10, 15]


def test_list_runnable_given_no_hit_returns_an_empty_page(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, FakeHub({}))

    assert client.get(f"{URL}?family=llm").get_json() == {
        "items": [],
        "total": 0,
        "scanned": 0,
        "skipped": 0,
    }


def test_list_runnable_given_a_failing_search_returns_502(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    hub = FakeHub({}, search_error=HubError("down"))
    _setup(app, client, session_store, tmp_path, hub)

    response = client.get(f"{URL}?family=llm")

    assert response.status_code == 502
    assert response.get_json()["detail"]["code"] == "hub_unavailable"


def test_list_runnable_given_unknown_machine_returns_404(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    response = client.get(f"{URL}?family=llm&machineId={uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "family=nope",
        "family=llm&kvBits=7",
        "family=llm&context=0",
        "family=llm&limit=0",
        "family=llm&limit=21",
        "family=llm&offset=-1",
    ],
)
def test_list_runnable_given_a_bad_query_returns_422(
    query: str,
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    tmp_path: Path,
) -> None:
    _setup(app, client, session_store, tmp_path, _mixed_hub())

    assert client.get(f"{URL}?{query}").status_code == 422


def test_list_runnable_given_no_session_returns_401(
    app: Flask, client: FlaskClient
) -> None:
    assert client.get(f"{URL}?family=llm").status_code == 401
