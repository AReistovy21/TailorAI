import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.catalog.service import read_requirements
from app.lab.hf_connector.client import JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError
from app.lab.hf_connector.service import InvalidConfigError
from conftest import FakeSessionStore


def _info(total: int | None = 8_030_261_248, **extra: object) -> JsonObject:
    info: JsonObject = {
        "gated": False,
        "tags": ["license:apache-2.0"],
        "siblings": [
            {"rfilename": "README.md", "size": 5000},
            {"rfilename": "config.json", "size": 700},
            {"rfilename": "model-00001-of-00002.safetensors", "size": 5_000_000_000},
            {"rfilename": "model-00002-of-00002.safetensors", "size": 2_000_000_000},
        ],
    }
    if total is not None:
        info["safetensors"] = {"total": total}
    info.update(extra)
    return info


DENSE: JsonObject = {
    "num_hidden_layers": 32,
    "num_attention_heads": 32,
    "num_key_value_heads": 8,
    "hidden_size": 4096,
    "intermediate_size": 14336,
    "max_position_embeddings": 8192,
}
# Mixtral 8x7B: expert = 3 * 4096 * 14336 = 176_160_768 per layer;
# inactive = (8 - 2) * 32 * 176_160_768 = 33_822_867_456.
MIXTRAL: JsonObject = DENSE | {"num_local_experts": 8, "num_experts_per_tok": 2}
# Qwen3-30B-A3B: expert = 3 * 2048 * 768 = 4_718_592 per layer;
# inactive = (128 - 8) * 48 * 4_718_592 = 27_179_089_920.
QWEN_MOE: JsonObject = {
    "num_hidden_layers": 48,
    "num_attention_heads": 32,
    "num_key_value_heads": 4,
    "head_dim": 128,
    "hidden_size": 2048,
    "intermediate_size": 6144,
    "moe_intermediate_size": 768,
    "num_experts": 128,
    "num_experts_per_tok": 8,
    "max_position_embeddings": 40960,
}


class FakeHub:
    def __init__(
        self,
        info: JsonObject | None = None,
        config: JsonObject | None = None,
        error: Exception | None = None,
    ) -> None:
        self.info = info if info is not None else _info()
        self.config = config
        self.error = error
        self.requested: list[str] = []

    def model_info(self, model_id: str) -> JsonObject:
        self.requested.append(model_id)
        if self.error:
            raise self.error
        return self.info

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        return self.config if filename == "config.json" else None


def test_read_requirements_given_dense_model_lists_files_active_equals_total() -> None:
    result = read_requirements(FakeHub(config=DENSE), "org/dense")

    assert result.num_hidden_layers == 32
    assert result.num_key_value_heads == 8
    assert result.head_dim == 128  # 4096 / 32
    assert result.license == "apache-2.0"
    assert [(f.name, f.size_bytes, f.format) for f in result.weight_files] == [
        ("model-00001-of-00002.safetensors", 5_000_000_000, "safetensors"),
        ("model-00002-of-00002.safetensors", 2_000_000_000, "safetensors"),
    ]
    assert result.total_parameters == 8_030_261_248
    assert result.active_parameters == 8_030_261_248
    assert (result.num_experts, result.experts_per_token) == (None, None)


def test_read_requirements_given_gguf_repo_lists_one_file_per_quantization() -> None:
    siblings = [
        {"rfilename": "m-Q4_K_M.gguf", "size": 4_000},
        {"rfilename": "m-Q8_0.gguf", "size": 8_000},
        {"rfilename": "m-nosize.gguf"},
    ]
    result = read_requirements(
        FakeHub(info=_info(siblings=siblings), config=DENSE), "org/gguf"
    )

    assert [(f.name, f.size_bytes, f.format) for f in result.weight_files] == [
        ("m-Q4_K_M.gguf", 4_000, "gguf"),
        ("m-Q8_0.gguf", 8_000, "gguf"),
    ]


def test_read_requirements_given_mixtral_shape_computes_active_parameters() -> None:
    result = read_requirements(
        FakeHub(info=_info(total=46_702_792_704), config=MIXTRAL), "org/mixtral"
    )

    assert result.total_parameters == 46_702_792_704
    assert result.active_parameters == 12_879_925_248
    assert (result.num_experts, result.experts_per_token) == (8, 2)


def test_read_requirements_given_moe_intermediate_size_uses_it_for_expert_size() -> (
    None
):
    result = read_requirements(
        FakeHub(info=_info(total=30_532_122_624), config=QWEN_MOE), "org/qwen-moe"
    )

    assert result.active_parameters == 3_353_032_704
    assert (result.num_experts, result.experts_per_token) == (128, 8)


def _without(config: JsonObject, *keys: str) -> JsonObject:
    return {k: v for k, v in config.items() if k not in keys}


@pytest.mark.parametrize(
    "config",
    [
        QWEN_MOE | {"mlp_only_layers": [0]},
        QWEN_MOE | {"decoder_sparse_step": 2},
        _without(QWEN_MOE, "moe_intermediate_size", "intermediate_size"),
        _without(QWEN_MOE, "num_experts_per_tok"),
    ],
    ids=["mlp_only_layers", "sparse_step", "no_expert_size", "no_experts_per_token"],
)
def test_read_requirements_given_moe_with_unusable_layout_active_is_unknown(
    config: JsonObject,
) -> None:
    result = read_requirements(
        FakeHub(info=_info(total=30_532_122_624), config=config), "org/qwen-moe"
    )

    assert result.total_parameters == 30_532_122_624
    assert result.active_parameters is None


def test_read_requirements_given_no_parameter_count_reports_unknown() -> None:
    result = read_requirements(FakeHub(info=_info(total=None), config=MIXTRAL), "o/m")

    assert result.total_parameters is None
    assert result.active_parameters is None


def test_read_requirements_given_gated_model_sets_flag() -> None:
    result = read_requirements(FakeHub(info=_info(gated="auto"), config=DENSE), "o/m")

    assert result.gated is True


def test_read_requirements_given_missing_config_raises_invalid_config() -> None:
    with pytest.raises(InvalidConfigError):
        read_requirements(FakeHub(config=None), "org/noconfig")


@pytest.fixture
def logged_in(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> FlaskClient:
    app.extensions["lab_hub_client"] = FakeHub(config=DENSE)
    client.set_cookie(SESSION_COOKIE, create_session(session_store, uuid.uuid4()))
    return client


def _use(app: Flask, hub: FakeHub) -> None:
    app.extensions["lab_hub_client"] = hub


def test_get_requirements_given_model_returns_camel_case_body(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get("/api/lab/catalog/requirements?modelId=org/dense")

    assert response.status_code == 200
    body = response.get_json()
    assert body["modelId"] == "org/dense"
    assert body["numKeyValueHeads"] == 8
    assert body["headDim"] == 128
    assert body["isMoe"] is False
    assert body["totalParameters"] == body["activeParameters"] == 8_030_261_248
    assert body["weightFiles"][0] == {
        "name": "model-00001-of-00002.safetensors",
        "sizeBytes": 5_000_000_000,
        "format": "safetensors",
    }


def test_get_requirements_given_moe_marks_is_moe(
    app: Flask, logged_in: FlaskClient
) -> None:
    _use(app, FakeHub(info=_info(total=46_702_792_704), config=MIXTRAL))

    body = logged_in.get("/api/lab/catalog/requirements?modelId=o/m").get_json()

    assert body["isMoe"] is True
    assert body["numExperts"] == 8
    assert body["activeParameters"] == 12_879_925_248


def test_get_requirements_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.get("/api/lab/catalog/requirements?modelId=org/m")

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "modelId=",
        "modelId=noslash",
        "modelId=../../etc/passwd",
        "modelId=a/b/c",
        "modelId=a/b%3Fx%3D1",
    ],
)
def test_get_requirements_given_invalid_model_id_returns_422_without_calling_hub(
    app: Flask, logged_in: FlaskClient, query: str
) -> None:
    hub = FakeHub(config=DENSE)
    _use(app, hub)

    response = logged_in.get(f"/api/lab/catalog/requirements?{query}")

    assert response.status_code == 422
    assert hub.requested == []


@pytest.mark.parametrize(
    ("hub", "status", "code"),
    [
        (FakeHub(error=ModelNotFoundError("nf")), 404, "model_not_found"),
        (FakeHub(error=HubAccessError(403)), 502, "hub_access_denied"),
        (FakeHub(error=HubError("down")), 502, "hub_unavailable"),
        (FakeHub(config=None), 422, "invalid_model_config"),
    ],
)
def test_get_requirements_given_hub_problem_returns_documented_error(
    app: Flask, logged_in: FlaskClient, hub: FakeHub, status: int, code: str
) -> None:
    _use(app, hub)

    response = logged_in.get("/api/lab/catalog/requirements?modelId=org/m")

    assert response.status_code == status
    assert response.get_json()["detail"]["code"] == code


def test_read_requirements_given_tiny_total_active_is_unknown() -> None:
    result = read_requirements(
        FakeHub(info=_info(total=1_000_000), config=MIXTRAL), "org/mixtral"
    )

    assert result.active_parameters is None


# P1.26 F1: a GGUF repo without a usable config.json stays downloadable.
GGUF_ONLY = [
    {"rfilename": "README.md", "size": 5000},
    {"rfilename": "qwen-q4_k_m.gguf", "size": 400_000_000},
    {"rfilename": "qwen-q8_0.gguf", "size": 600_000_000},
]


@pytest.mark.parametrize(
    "config",
    [None, {"num_hidden_layers": "many"}],
    ids=["no_config", "broken_config"],
)
def test_read_requirements_given_gguf_repo_without_usable_config_fit_is_unknown(
    config: JsonObject | None,
) -> None:
    hub = FakeHub(info=_info(total=None, siblings=GGUF_ONLY), config=config)

    result = read_requirements(hub, "Qwen/Qwen2.5-0.5B-Instruct-GGUF")

    assert result.fit_status == "unknown"
    assert [(f.name, f.format) for f in result.weight_files] == [
        ("qwen-q4_k_m.gguf", "gguf"),
        ("qwen-q8_0.gguf", "gguf"),
    ]
    assert (result.num_hidden_layers, result.num_key_value_heads) == (None, None)
    assert (result.head_dim, result.max_position_embeddings) == (None, None)
    assert (result.license, result.gated) == ("apache-2.0", False)


def test_read_requirements_given_usable_config_fit_is_available() -> None:
    assert read_requirements(FakeHub(config=DENSE), "o/m").fit_status == "available"


def test_read_requirements_given_safetensors_repo_with_broken_config_raises() -> None:
    with pytest.raises(InvalidConfigError):
        read_requirements(FakeHub(config={"num_hidden_layers": 0}), "o/m")


def test_read_requirements_given_no_weight_file_and_no_config_raises() -> None:
    readme = [{"rfilename": "README.md", "size": 5000}]
    with pytest.raises(InvalidConfigError):
        read_requirements(FakeHub(info=_info(siblings=readme), config=None), "o/m")


def test_get_requirements_given_gguf_repo_without_config_returns_unknown_fit(
    app: Flask, logged_in: FlaskClient
) -> None:
    _use(app, FakeHub(info=_info(total=None, siblings=GGUF_ONLY), config=None))

    response = logged_in.get("/api/lab/catalog/requirements?modelId=org/gguf")

    assert response.status_code == 200
    body = response.get_json()
    assert body["fitStatus"] == "unknown"
    assert body["numHiddenLayers"] is None
    assert body["headDim"] is None
    assert [f["name"] for f in body["weightFiles"]] == [
        "qwen-q4_k_m.gguf",
        "qwen-q8_0.gguf",
    ]


def test_get_requirements_given_usable_config_returns_available_fit(
    logged_in: FlaskClient,
) -> None:
    body = logged_in.get("/api/lab/catalog/requirements?modelId=o/m").get_json()

    assert body["fitStatus"] == "available"


def test_get_requirements_given_safetensors_repo_without_config_still_returns_422(
    app: Flask, logged_in: FlaskClient
) -> None:
    _use(app, FakeHub(config=None))

    response = logged_in.get("/api/lab/catalog/requirements?modelId=o/m")

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_model_config"
