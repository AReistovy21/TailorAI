"""P5.2: layer contribution analysis (API tests need core and lab test DB URLs)."""

import json
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.jobs.runner import JobContext
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.models import Artifact
from app.lab.quantization.layers.service import (
    FloatArray,
    LayerTrace,
    TransformersHiddenStateSource,
    compute_layer_contributions,
    expert_frequency,
    layer_contribution,
)
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401
    data_dir,
    lab_url,
)
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

URL = "/api/lab/layer-analyses"
CALIBRATION_URL = "/api/lab/calibration-sets"
CONTRACT_PATH = Path(__file__).resolve().parents[6] / "contracts" / "P5.2.openapi.json"


class FakeHiddenStateSource:
    """In-memory HiddenStateSource for tests; never loads a real model."""

    def __init__(
        self,
        hidden_states: tuple[FloatArray, ...] | None = None,
        router_logits: tuple[FloatArray | None, ...] | None = None,
        top_k: int = 1,
    ) -> None:
        h0 = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
        h1 = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)  # contrib 0.0
        h2 = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)  # contrib 1.0
        self._hidden_states = hidden_states or (h0, h1, h2)
        self._router_logits = router_logits
        self._top_k = top_k
        self.calls: list[tuple[Path, str, int | None]] = []

    def collect(
        self,
        model_dir: Path,
        calibration_text: str,
        max_tokens: int | None,
        job: JobContext,
    ) -> LayerTrace:
        self.calls.append((model_dir, calibration_text, max_tokens))
        job.set_progress(50, "Running forward pass")
        tokens = int(self._hidden_states[0].shape[0])
        return LayerTrace(
            tokens=tokens,
            hidden_states=self._hidden_states,
            router_logits=self._router_logits,
            top_k=self._top_k,
        )


# --- Pure function tests: cosine similarity & expert frequency ---


def test_layer_contribution_given_identical_vectors_returns_zero() -> None:
    x = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    assert layer_contribution(x, x) == pytest.approx(0.0, abs=1e-9)


def test_layer_contribution_given_scaled_vectors_returns_zero() -> None:
    x = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float64)
    y = 5.0 * x
    assert layer_contribution(x, y) == pytest.approx(0.0, abs=1e-9)


def test_layer_contribution_given_orthogonal_vectors_returns_one() -> None:
    x = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    y = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    assert layer_contribution(x, y) == pytest.approx(1.0, abs=1e-9)


def test_layer_contribution_given_opposite_vectors_returns_two() -> None:
    x = np.array([[1.0, 0.0], [0.0, -2.0]], dtype=np.float64)
    y = -x
    assert layer_contribution(x, y) == pytest.approx(2.0, abs=1e-9)


def test_layer_contribution_given_mixed_tokens_returns_mean_contribution() -> None:
    x = np.array([[1.0, 0.0], [1.0, 0.0]], dtype=np.float64)
    y = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    # token 0: cos=1.0; token 1: cos=0.0 -> mean=0.5 -> contribution=0.5
    assert layer_contribution(x, y) == pytest.approx(0.5, abs=1e-9)


def test_layer_contribution_given_zero_vectors_handles_boundary() -> None:
    zero = np.array([[0.0, 0.0]], dtype=np.float64)
    nonzero = np.array([[1.0, 0.0]], dtype=np.float64)
    assert layer_contribution(zero, zero) == pytest.approx(0.0, abs=1e-9)
    assert layer_contribution(zero, nonzero) == pytest.approx(1.0, abs=1e-9)


def test_expert_frequency_given_router_logits_returns_per_expert_share() -> None:
    logits = np.array(
        [
            [3.0, 1.0, 0.0],  # expert 0
            [2.0, 0.5, 0.1],  # expert 0
            [0.1, 4.0, 0.2],  # expert 1
            [0.0, 0.1, 5.0],  # expert 2
        ],
        dtype=np.float64,
    )
    assert expert_frequency(logits, top_k=1) == pytest.approx([0.5, 0.25, 0.25])
    # top-2: (0,1), (0,1), (1,2), (2,1) -> counts [2, 4, 2] / 8 = [0.25, 0.5, 0.25]
    assert expert_frequency(logits, top_k=2) == pytest.approx([0.25, 0.5, 0.25])


def test_compute_layer_contributions_given_dense_model_sets_expert_frequency_none() -> (
    None
):
    h0 = np.array([[1.0, 0.0]], dtype=np.float64)
    h1 = np.array([[1.0, 0.0]], dtype=np.float64)
    h2 = np.array([[0.0, 1.0]], dtype=np.float64)
    layers = compute_layer_contributions((h0, h1, h2))
    assert len(layers) == 2
    assert layers[0].layer == 0
    assert layers[0].contribution == pytest.approx(0.0, abs=1e-9)
    assert layers[0].expert_frequency is None
    assert layers[1].layer == 1
    assert layers[1].contribution == pytest.approx(1.0, abs=1e-9)
    assert layers[1].expert_frequency is None


def test_compute_layer_contributions_given_moe_logits_populates_expert_frequency() -> (
    None
):
    h0 = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    h1 = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    router = (np.array([[2.0, 0.0], [0.0, 2.0]], dtype=np.float64),)
    layers = compute_layer_contributions((h0, h1), router_logits=router, top_k=1)
    assert len(layers) == 1
    assert layers[0].expert_frequency == pytest.approx([0.5, 0.5])


# --- Fixtures for API and DB tests ---


@pytest.fixture
def fake_source() -> FakeHiddenStateSource:
    return FakeHiddenStateSource()


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
    fake_source: FakeHiddenStateSource,
) -> Iterator[Flask]:
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=data_dir,
        hf_token_key=Fernet.generate_key().decode(),
    )
    yield create_app(
        settings,
        session_store=session_store,
        mailer=mailer,
        layer_source=fake_source,
    )


@pytest.fixture(autouse=True)
def clean_tables(lab_url: str) -> None:  # noqa: F811
    async def _clean() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(
                text("TRUNCATE layer_analyses, calibration_sets, artifacts")
            )
            await s.commit()

    run(_clean())


def _create_artifact(
    lab_url_: str,
    data_dir_: Path,
    owner_id: uuid.UUID,
    *,
    is_folder: bool,
) -> uuid.UUID:
    artifact_id = uuid.uuid4()
    rel = f"artifacts/{artifact_id.hex}"
    target = data_dir_ / rel
    if is_folder:
        target.mkdir(parents=True, exist_ok=True)
        (target / "config.json").write_text("{}", encoding="utf-8")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"GGUF")

    async def _insert() -> None:
        async with build_lab_sessionmaker(lab_url_)() as s:
            s.add(
                Artifact(
                    id=artifact_id,
                    owner_id=owner_id,
                    source_model="org/m",
                    method="fp8" if is_folder else "gguf",
                    format="fp8" if is_folder else "Q4_K_M",
                    recipe_hash=artifact_id.hex + "0" * 32,
                    path=rel,
                    size_bytes=16,
                    sha256=artifact_id.hex + "a" * 32,
                    is_folder=is_folder,
                )
            )
            await s.commit()

    run(_insert())
    return artifact_id


def _create_calibration_set(client: FlaskClient, headers: dict[str, str]) -> str:
    res = client.post(CALIBRATION_URL, json={"profile": "finance"}, headers=headers)
    assert res.status_code == 201
    return str(res.get_json()["id"])


def _wait_for_analyses(client: FlaskClient, count: int) -> dict[str, Any]:
    for _ in range(100):
        body = client.get(URL).get_json()
        if body["total"] >= count:
            return dict(body)
        time.sleep(0.05)
    raise AssertionError("layer analysis job did not store the result")


# --- Contract test ---


def test_contract_given_p52_spec_all_routes_are_registered(app: Flask) -> None:
    spec = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    routes = {
        (rule.rule, method)
        for rule in app.url_map.iter_rules()
        for method in rule.methods or ()
    }
    expected = {
        (path.replace("{", "<").replace("}", ">"), method.upper())
        for path, ops in spec["paths"].items()
        for method in ops
        if method in {"get", "post", "put", "patch", "delete"}
    }
    assert expected <= routes


# --- Endpoint tests ---


def test_start_given_folder_artifact_returns_202_and_persists_analysis(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    artifact_id = _create_artifact(lab_url, data_dir, session.user_id, is_folder=True)
    cal_id = _create_calibration_set(client, session.headers)

    res = client.post(
        URL,
        json={
            "artifactId": str(artifact_id),
            "calibrationSetId": cal_id,
            "maxTokens": 64,
        },
        headers=session.headers,
    )
    assert res.status_code == 202
    job = res.get_json()
    assert job["kind"] == "layer_analysis"

    listed = _wait_for_analyses(client, 1)
    assert listed["total"] == 1
    item = listed["items"][0]
    assert item["artifactId"] == str(artifact_id)
    assert item["calibrationSetId"] == cal_id
    assert item["tokens"] == 2
    assert len(item["layers"]) == 2
    assert item["layers"][0] == {
        "layer": 0,
        "contribution": pytest.approx(0.0, abs=1e-9),
        "expertFrequency": None,
    }
    assert item["layers"][1] == {
        "layer": 1,
        "contribution": pytest.approx(1.0, abs=1e-9),
        "expertFrequency": None,
    }
    assert isinstance(item["configHash"], str) and len(item["configHash"]) == 64
    assert "createdAt" in item
    assert "ownerId" not in item

    detail = client.get(f"{URL}/{item['id']}")
    assert detail.status_code == 200
    assert detail.get_json() == item


def test_start_given_moe_source_persists_expert_frequency(
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> None:
    h0 = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    h1 = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    router = (np.array([[3.0, 1.0], [0.0, 2.0]], dtype=np.float64),)
    moe_source = FakeHiddenStateSource(
        hidden_states=(h0, h1), router_logits=router, top_k=1
    )
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=data_dir,
        hf_token_key=Fernet.generate_key().decode(),
    )
    moe_app = create_app(
        settings,
        session_store=session_store,
        mailer=mailer,
        layer_source=moe_source,
    )
    moe_client = moe_app.test_client()
    from conftest import create_user, sign_in

    user_id = create_user(moe_app, f"{uuid.uuid4().hex[:8]}@example.com", "x" * 12)
    session = sign_in(moe_client, session_store, user_id)
    artifact_id = _create_artifact(lab_url, data_dir, user_id, is_folder=True)
    cal_id = _create_calibration_set(moe_client, session.headers)

    res = moe_client.post(
        URL,
        json={"artifactId": str(artifact_id), "calibrationSetId": cal_id},
        headers=session.headers,
    )
    assert res.status_code == 202
    listed = _wait_for_analyses(moe_client, 1)
    assert listed["items"][0]["layers"][0]["expertFrequency"] == pytest.approx(
        [0.5, 0.5]
    )


def test_start_given_non_folder_artifact_returns_409_analysis_unsupported(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    artifact_id = _create_artifact(lab_url, data_dir, session.user_id, is_folder=False)
    cal_id = _create_calibration_set(client, session.headers)

    res = client.post(
        URL,
        json={"artifactId": str(artifact_id), "calibrationSetId": cal_id},
        headers=session.headers,
    )
    assert res.status_code == 409
    assert res.get_json()["detail"]["code"] == "analysis_unsupported"


def test_start_given_unknown_artifact_returns_404_artifact_not_found(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    cal_id = _create_calibration_set(client, session.headers)
    res = client.post(
        URL,
        json={"artifactId": str(uuid.uuid4()), "calibrationSetId": cal_id},
        headers=session.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "artifact_not_found"


def test_start_given_other_owners_artifact_returns_404_artifact_not_found(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    first = login()
    artifact_id = _create_artifact(lab_url, data_dir, first.user_id, is_folder=True)
    second = login()
    cal_id = _create_calibration_set(client, second.headers)

    res = client.post(
        URL,
        json={"artifactId": str(artifact_id), "calibrationSetId": cal_id},
        headers=second.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "artifact_not_found"


def test_start_given_unknown_calibration_set_returns_404_calibration_set_not_found(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    artifact_id = _create_artifact(lab_url, data_dir, session.user_id, is_folder=True)
    res = client.post(
        URL,
        json={"artifactId": str(artifact_id), "calibrationSetId": str(uuid.uuid4())},
        headers=session.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "calibration_set_not_found"


def test_start_given_other_owners_calibration_set_returns_404(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    first = login()
    cal_id = _create_calibration_set(client, first.headers)
    second = login()
    artifact_id = _create_artifact(lab_url, data_dir, second.user_id, is_folder=True)

    res = client.post(
        URL,
        json={"artifactId": str(artifact_id), "calibrationSetId": cal_id},
        headers=second.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "calibration_set_not_found"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"artifactId": "not-a-uuid", "calibrationSetId": str(uuid.uuid4())},
        {
            "artifactId": str(uuid.uuid4()),
            "calibrationSetId": str(uuid.uuid4()),
            "maxTokens": 0,
        },
        {
            "artifactId": str(uuid.uuid4()),
            "calibrationSetId": str(uuid.uuid4()),
            "unexpected": True,
        },
    ],
)
def test_start_given_invalid_body_returns_422(
    client: FlaskClient, login: LoginFactory, body: dict[str, object]
) -> None:
    session = login()
    assert client.post(URL, json=body, headers=session.headers).status_code == 422


def test_start_without_session_returns_401(client: FlaskClient) -> None:
    res = client.post(
        URL,
        json={"artifactId": str(uuid.uuid4()), "calibrationSetId": str(uuid.uuid4())},
    )
    assert res.status_code == 401


def test_list_returns_only_callers_analyses_with_paging(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    first = login()
    a1 = _create_artifact(lab_url, data_dir, first.user_id, is_folder=True)
    c1 = _create_calibration_set(client, first.headers)
    client.post(
        URL,
        json={"artifactId": str(a1), "calibrationSetId": c1},
        headers=first.headers,
    )
    client.post(
        URL,
        json={"artifactId": str(a1), "calibrationSetId": c1, "maxTokens": 32},
        headers=first.headers,
    )
    first_all = _wait_for_analyses(client, 2)
    assert first_all["total"] == 2
    page = client.get(f"{URL}?limit=1&offset=1").get_json()
    assert page["total"] == 2 and len(page["items"]) == 1

    login()
    assert client.get(URL).get_json() == {"items": [], "total": 0}


def test_list_without_session_returns_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401


def test_get_given_unknown_id_returns_404_analysis_not_found(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    res = client.get(f"{URL}/{uuid.uuid4()}")
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "analysis_not_found"


def test_get_given_other_owners_analysis_returns_404_analysis_not_found(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
) -> None:
    first = login()
    a1 = _create_artifact(lab_url, data_dir, first.user_id, is_folder=True)
    c1 = _create_calibration_set(client, first.headers)
    client.post(
        URL,
        json={"artifactId": str(a1), "calibrationSetId": c1},
        headers=first.headers,
    )
    analysis_id = _wait_for_analyses(client, 1)["items"][0]["id"]

    login()
    res = client.get(f"{URL}/{analysis_id}")
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "analysis_not_found"


def test_get_given_invalid_uuid_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    assert client.get(f"{URL}/not-a-uuid").status_code == 422


def test_get_without_session_returns_401(client: FlaskClient) -> None:
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


# --- Real-library smoke test for TransformersHiddenStateSource ---


def test_transformers_source_given_tiny_local_model_returns_hidden_states(
    tmp_path: Path,
) -> None:
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

    vocab = {"<unk>": 0, "hello": 1, "world": 2, "test": 3, "model": 4}
    tok = Tokenizer(WordLevel(vocab=vocab, unk_token="<unk>"))
    tok.pre_tokenizer = Whitespace()
    # transformers stub leaves PreTrainedTokenizerFast.__init__ untyped
    fast_tok = PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]
        tokenizer_object=tok, unk_token="<unk>"
    )

    model_dir = tmp_path / "tiny_gpt2"
    model_dir.mkdir()
    fast_tok.save_pretrained(str(model_dir))
    config = GPT2Config(
        vocab_size=len(vocab),
        n_positions=32,
        n_embd=16,
        n_layer=2,
        n_head=2,
    )
    GPT2LMHeadModel(config).save_pretrained(str(model_dir))

    class _StubJob:
        def log(self, line: str) -> None:
            pass

        def set_progress(
            self,
            percent: int,
            message: str | None = None,
            bytes_per_second: int | None = None,
            eta_seconds: int | None = None,
        ) -> None:
            pass

        def is_cancelled(self) -> bool:
            return False

    trace = TransformersHiddenStateSource().collect(
        model_dir,
        "hello world test model hello world",
        max_tokens=6,
        job=_StubJob(),  # type: ignore[arg-type]
    )
    assert trace.tokens == 6
    assert len(trace.hidden_states) == 3  # embedding + 2 layers
    layers = compute_layer_contributions(
        trace.hidden_states, trace.router_logits, trace.top_k
    )
    assert len(layers) == 2
    assert all(0.0 <= item.contribution <= 2.0 for item in layers)
    assert all(item.expert_frequency is None for item in layers)
