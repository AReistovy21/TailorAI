import uuid
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore
from app.lab.hf_connector.client import JsonObject
from conftest import FakeSessionStore

GIB = 1024**3
CONFIG: JsonObject = {
    "num_hidden_layers": 32,
    "num_attention_heads": 32,
    "num_key_value_heads": 8,
    "hidden_size": 4096,
    "intermediate_size": 14336,
    "max_position_embeddings": 8192,
}


class FakeHub:
    def __init__(self, total: int | None = 8_030_261_248) -> None:
        self.info: JsonObject = {
            "gated": False,
            "tags": [],
            "siblings": [
                {"rfilename": "m-Q4_K_M.gguf", "size": 5_000_000_000},
                {"rfilename": "config.json", "size": 700},
            ],
        }
        if total is not None:
            self.info["safetensors"] = {"total": total}

    def model_info(self, model_id: str) -> JsonObject:
        return self.info

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        return CONFIG if filename == "config.json" else None


class FakeProbe:
    def read(self) -> Hardware:
        return Hardware(
            os="Windows",
            os_version="11",
            cpu_count=8,
            ram_total_bytes=64 * GIB,
            disk_free_bytes=100_000_000_000,
            gpus=[Gpu(name="RTX 3090", vram_total_mb=24576, vram_free_mb=24576)],
        )


def _logged_in(
    app: Flask,
    client: FlaskClient,
    store: FakeSessionStore,
    tmp_path: Path,
    hub: FakeHub | None = None,
) -> None:
    app.extensions["lab_hub_client"] = hub or FakeHub()
    app.extensions["lab_hardware_probe"] = FakeProbe()
    app.extensions["lab_profile_store"] = ProfileStore(tmp_path)
    app.extensions["lab_gpu_bandwidth"] = {"RTX 3090": 936.0}
    client.set_cookie(SESSION_COOKIE, create_session(store, uuid.uuid4()))


def test_get_fit_given_a_gguf_file_returns_the_estimate(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    response = client.get("/api/lab/fit?modelId=org/m&weightFile=m-Q4_K_M.gguf")

    assert response.status_code == 200
    assert response.get_json() == {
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


def test_get_fit_given_no_weight_file_assumes_unquantized_16_bit(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    body = client.get("/api/lab/fit?modelId=org/m").get_json()

    assert body["weightBytes"] == 16_060_522_496  # 8_030_261_248 * 2
    assert body["requiredBytes"] == 17_671_135_232


def test_get_fit_given_context_and_kv_bits_uses_them(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    body = client.get(
        "/api/lab/fit?modelId=org/m&weightFile=m-Q4_K_M.gguf&context=8192&kvBits=8"
    ).get_json()

    assert (body["context"], body["kvBits"]) == (8192, 8)
    assert body["kvCacheBytes"] == 536_870_912


def test_get_fit_given_no_parameter_count_and_no_file_is_unknown(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path, hub=FakeHub(total=None))

    body = client.get("/api/lab/fit?modelId=org/m").get_json()

    assert body["verdict"] == "unknown"
    assert body["reason"]


def test_get_fit_given_a_file_the_model_lacks_returns_404(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    response = client.get("/api/lab/fit?modelId=org/m&weightFile=nope.gguf")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "weight_file_not_found"


def test_get_fit_given_unknown_machine_returns_404(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    response = client.get(f"/api/lab/fit?modelId=org/m&machineId={uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_get_fit_given_bad_query_returns_422(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path)

    for query in ("modelId=nope", "modelId=org/m&kvBits=7", "modelId=org/m&context=0"):
        assert client.get(f"/api/lab/fit?{query}").status_code == 422


def test_get_fit_given_no_session_returns_401(app: Flask, client: FlaskClient) -> None:
    assert client.get("/api/lab/fit?modelId=org/m").status_code == 401


class NoConfigHub(FakeHub):
    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        return None


def test_get_fit_given_gguf_repo_without_config_returns_422_invalid_model_config(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    _logged_in(app, client, session_store, tmp_path, NoConfigHub())

    response = client.get("/api/lab/fit?modelId=org/m&weightFile=m-Q4_K_M.gguf")

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_model_config"
