"""P5.3: mixed precision per tensor (API tests need core and lab test DB URLs)."""

import json
import re
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from pydantic import ValidationError
from sqlalchemy import text

from app.core.errors import ConflictError, UnprocessableError
from app.core.jobs.runner import JobContext
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.gguf.plugin import (
    BITS_TO_GGUF_TYPE,
    GgufQuantizer,
    LlamaCppTools,
)
from app.lab.quantization.gguf.tests.test_plugin import FakeJob, FakeRunner
from app.lab.quantization.layers.models import LayerAnalysis
from app.lab.quantization.layers.schemas import LayerContribution
from app.lab.quantization.mixed.schemas import MixedPlanCreate, MixedRule
from app.lab.quantization.mixed.service import build_plan
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.schemas import QuantizationCreate
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401
    data_dir,
    lab_url,
)
from app.lab.recipes.schema import Recipe
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

URL = "/api/lab/mixed-plans"
QUANTIZE_URL = "/api/lab/quantizations"
CONTRACT_PATH = Path(__file__).resolve().parents[6] / "contracts" / "P5.3.openapi.json"


def _layers(contributions: list[float]) -> list[LayerContribution]:
    return [
        LayerContribution(layer=i, contribution=value)
        for i, value in enumerate(contributions)
    ]


class _CapturingGgufQuantizer:
    """Fake gguf plugin that records every Recipe passed to execute."""

    metadata = PluginMetadata("gguf", frozenset({"Q4_K_M"}), "optional", "cpu", 1)

    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir
        self.recipes: list[Recipe] = []

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.method == "gguf" and recipe.format in self.metadata.formats

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=5, seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        self.recipes.append(recipe)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        out = self.out_dir / f"{job.job_id.hex}.gguf"
        out.write_bytes(b"GGUF" + job.job_id.bytes)
        return out

    def verify(self, artifact: Path) -> bool:
        return True


# --- Pure function tests: build_plan & estimatedBitsPerWeight ---


def test_build_plan_given_eight_blocks_returns_expected_golden_plan() -> None:
    analysis_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    # Block 0 (0.01) and block 7 (0.02) are lowest overall, but must stay sensitive.
    # Middle blocks 1..6: lowest two are block 5 (0.10) and block 2 (0.20).
    layers = _layers([0.01, 0.80, 0.20, 0.50, 0.70, 0.10, 0.60, 0.02])
    request = MixedPlanCreate(analysis_id=analysis_id, base_bits=4)

    plan = build_plan(layers, request)

    assert plan.analysis_id == analysis_id
    assert plan.layers == 8
    assert plan.base_bits == 4
    expected_overrides = {
        r"^token_embd\.weight$": 8,
        r"^output\.weight$": 8,
        r"^blk\.0\.": 8,
        r"^blk\.7\.": 8,
        r"^blk\.\d+\.attn_v\.weight$": 8,
        r"^blk\.\d+\.attn_output\.weight$": 8,
        r"^blk\.5\.(?!attn_v\.|attn_output\.)": 3,
        r"^blk\.2\.(?!attn_v\.|attn_output\.)": 3,
    }
    assert plan.tensor_overrides == expected_overrides
    assert list(plan.tensor_overrides.items()) == list(expected_overrides.items())
    assert plan.rules == [
        MixedRule(
            pattern=r"^token_embd\.weight$", bits=8, reason="sensitive", layer=None
        ),
        MixedRule(pattern=r"^output\.weight$", bits=8, reason="sensitive", layer=None),
        MixedRule(pattern=r"^blk\.0\.", bits=8, reason="sensitive", layer=0),
        MixedRule(pattern=r"^blk\.7\.", bits=8, reason="sensitive", layer=7),
        MixedRule(
            pattern=r"^blk\.\d+\.attn_v\.weight$",
            bits=8,
            reason="sensitive",
            layer=None,
        ),
        MixedRule(
            pattern=r"^blk\.\d+\.attn_output\.weight$",
            bits=8,
            reason="sensitive",
            layer=None,
        ),
        MixedRule(
            pattern=r"^blk\.5\.(?!attn_v\.|attn_output\.)",
            bits=3,
            reason="low_contribution",
            layer=5,
        ),
        MixedRule(
            pattern=r"^blk\.2\.(?!attn_v\.|attn_output\.)",
            bits=3,
            reason="low_contribution",
            layer=2,
        ),
    ]


def test_build_plan_given_first_and_last_lowest_never_places_them_in_low_group() -> (
    None
):
    layers = _layers([0.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.0])
    request = MixedPlanCreate(
        analysis_id=uuid.uuid4(), base_bits=4, low_share_percent=50
    )

    plan = build_plan(layers, request)
    low_layers = [r.layer for r in plan.rules if r.reason == "low_contribution"]

    assert 0 not in low_layers
    assert 7 not in low_layers
    assert low_layers == [6, 5, 4, 3]


def test_build_plan_given_tied_contributions_breaks_ties_by_lower_layer_index() -> None:
    # Middle blocks 1..6 all have identical contribution 0.5.
    layers = _layers([0.1, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.1])
    request = MixedPlanCreate(
        analysis_id=uuid.uuid4(), base_bits=4, low_share_percent=25
    )

    plan = build_plan(layers, request)
    low_layers = [r.layer for r in plan.rules if r.reason == "low_contribution"]

    assert low_layers == [1, 2]


def test_build_plan_given_low_share_percent_bounds_computes_expected_k() -> None:
    layers = _layers([0.5, 0.6, 0.1, 0.2, 0.3, 0.4, 0.7, 0.5])

    plan_min = build_plan(
        layers,
        MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4, low_share_percent=5),
    )
    low_min = [r.layer for r in plan_min.rules if r.reason == "low_contribution"]
    assert low_min == [2]  # round(8 * 0.05) = 0 -> max(1, 0) = 1

    plan_max = build_plan(
        layers,
        MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4, low_share_percent=50),
    )
    low_max = [r.layer for r in plan_max.rules if r.reason == "low_contribution"]
    assert low_max == [2, 3, 4, 5]  # round(8 * 0.50) = 4


def test_build_plan_given_four_blocks_succeeds() -> None:
    layers = _layers([0.05, 0.4, 0.2, 0.05])
    request = MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4)

    plan = build_plan(layers, request)

    assert plan.layers == 4
    low_layers = [r.layer for r in plan.rules if r.reason == "low_contribution"]
    assert low_layers == [2]
    assert r"^blk\.3\." in plan.tensor_overrides


def test_build_plan_given_three_blocks_raises_analysis_too_small() -> None:
    layers = _layers([0.1, 0.2, 0.3])
    request = MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4)

    with pytest.raises(ConflictError) as exc_info:
        build_plan(layers, request)

    assert exc_info.value.code == "analysis_too_small"
    assert exc_info.value.status == 409


@pytest.mark.parametrize(("base_bits", "low_bits"), [(4, 4), (4, 5), (3, 3), (3, 4)])
def test_build_plan_given_low_bits_not_below_base_bits_raises_invalid_low_bits(
    base_bits: int, low_bits: int
) -> None:
    layers = _layers([0.1, 0.2, 0.3, 0.4])
    request = MixedPlanCreate.model_validate(
        {"analysisId": str(uuid.uuid4()), "baseBits": base_bits, "lowBits": low_bits}
    )

    with pytest.raises(UnprocessableError) as exc_info:
        build_plan(layers, request)

    assert exc_info.value.code == "invalid_low_bits"
    assert exc_info.value.status == 422


def test_build_plan_given_hand_computed_case_returns_expected_estimated_bpw() -> None:
    # 8 blocks, baseBits=4, lowBits=3, lowSharePercent=25 (k=2), sensitiveBits=8:
    #   2 sensitive blocks: 2 * 8.0 = 16.0
    #   2 low blocks:       2 * (0.875 * 3 + 0.125 * 8) = 2 * 3.625 = 7.25
    #   4 normal blocks:    4 * (0.875 * 4 + 0.125 * 8) = 4 * 4.500 = 18.0
    #   total = 41.25; 41.25 / 8 = 5.15625 -> 5.16
    layers_8 = _layers([0.1, 0.8, 0.2, 0.5, 0.7, 0.1, 0.6, 0.1])
    plan_8 = build_plan(
        layers_8,
        MixedPlanCreate(
            analysis_id=uuid.uuid4(),
            base_bits=4,
            low_bits=3,
            low_share_percent=25,
            sensitive_bits=8,
        ),
    )
    assert plan_8.estimated_bits_per_weight == 5.16

    # 4 blocks, baseBits=4, lowBits=2, lowSharePercent=25 (k=1), sensitiveBits=6:
    #   2 sensitive blocks: 2 * 6.0 = 12.0
    #   1 low block:        0.875 * 2 + 0.125 * 6 = 2.5
    #   1 normal block:     0.875 * 4 + 0.125 * 6 = 4.25
    #   total = 18.75; 18.75 / 4 = 4.6875 -> 4.69
    layers_4 = _layers([0.1, 0.8, 0.2, 0.1])
    plan_4 = build_plan(
        layers_4,
        MixedPlanCreate(
            analysis_id=uuid.uuid4(),
            base_bits=4,
            low_bits=2,
            low_share_percent=25,
            sensitive_bits=6,
        ),
    )
    assert plan_4.estimated_bits_per_weight == 4.69


def test_build_plan_given_generated_patterns_compile_and_match_target_gguf_names() -> (
    None
):
    # Block 5 and block 3 are the two lowest middle blocks.
    layers = _layers([0.01, 0.8, 0.7, 0.15, 0.6, 0.10, 0.5, 0.01])
    plan = build_plan(layers, MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4))

    compiled = {pattern: re.compile(pattern) for pattern in plan.tensor_overrides}

    assert compiled[r"^token_embd\.weight$"].search("token_embd.weight") is not None
    assert compiled[r"^output\.weight$"].search("output.weight") is not None
    assert compiled[r"^blk\.0\."].search("blk.0.attn_q.weight") is not None
    assert (
        compiled[r"^blk\.3\.(?!attn_v\.|attn_output\.)"].search("blk.3.ffn_down.weight")
        is not None
    )
    assert (
        compiled[r"^blk\.\d+\.attn_v\.weight$"].search("blk.5.attn_v.weight")
        is not None
    )
    assert (
        compiled[r"^blk\.\d+\.attn_output\.weight$"].search("blk.5.attn_output.weight")
        is not None
    )
    low_5 = compiled[r"^blk\.5\.(?!attn_v\.|attn_output\.)"]
    assert low_5.search("blk.5.ffn_down.weight") is not None
    assert low_5.search("blk.5.attn_v.weight") is None
    assert low_5.search("blk.5.attn_output.weight") is None


def test_build_plan_given_real_gguf_names_matches_exact_expected_rule_sets() -> None:
    # 12 blocks (0..11), low_share_percent=10 -> k=1; block 1 is lowest middle block.
    layers = _layers([0.01, 0.05, 0.8, 0.7, 0.6, 0.5, 0.5, 0.5, 0.5, 0.5, 0.9, 0.01])
    plan = build_plan(
        layers,
        MixedPlanCreate(analysis_id=uuid.uuid4(), base_bits=4, low_share_percent=10),
    )

    def matching_patterns(tensor_name: str) -> set[str]:
        return {
            rule.pattern
            for rule in plan.rules
            if re.search(rule.pattern, tensor_name) is not None
        }

    assert matching_patterns("token_embd.weight") == {r"^token_embd\.weight$"}
    assert matching_patterns("output.weight") == {r"^output\.weight$"}
    assert matching_patterns("blk.0.attn_q.weight") == {r"^blk\.0\."}
    assert matching_patterns("blk.3.attn_output.weight") == {
        r"^blk\.\d+\.attn_output\.weight$"
    }
    assert matching_patterns("blk.10.ffn_down.weight") == set()
    assert matching_patterns("blk.1.attn_k.weight") == {
        r"^blk\.1\.(?!attn_v\.|attn_output\.)"
    }


# --- Overrides schema, Recipe hash, and GgufQuantizer tests ---


def test_quantization_create_given_valid_overrides_accepts_them() -> None:
    req = QuantizationCreate.model_validate(
        {
            "sourceModel": "org/m",
            "method": "gguf",
            "format": "Q4_K_M",
            "engine": "llama.cpp",
            "tensorOverrides": {r"token_embd\.weight": 8, r"blk\.2\.": 3},
        }
    )
    assert req.tensor_overrides == {r"token_embd\.weight": 8, r"blk\.2\.": 3}

    # Empty or missing overrides are accepted for non-gguf methods too.
    req_empty = QuantizationCreate.model_validate(
        {
            "sourceModel": "org/m",
            "method": "fp8",
            "format": "FP8",
            "engine": "vllm",
            "tensorOverrides": {},
        }
    )
    assert req_empty.tensor_overrides == {}


def test_quantization_create_given_unsupported_bits_rejects_with_code() -> None:
    with pytest.raises(UnprocessableError) as exc_info:
        QuantizationCreate.model_validate(
            {
                "sourceModel": "org/m",
                "method": "gguf",
                "format": "Q4_K_M",
                "engine": "llama.cpp",
                "tensorOverrides": {r"blk\.0\.": 7},
            }
        )
    assert exc_info.value.code == "override_bits_unsupported"
    assert exc_info.value.status == 422


@pytest.mark.parametrize(
    "bad_pattern",
    [
        "(",
        "a" * 201,
        "blk\\.0\\.\x00weight",
        "",
    ],
)
def test_quantization_create_given_invalid_pattern_rejects_with_code(
    bad_pattern: str,
) -> None:
    with pytest.raises(UnprocessableError) as exc_info:
        QuantizationCreate.model_validate(
            {
                "sourceModel": "org/m",
                "method": "gguf",
                "format": "Q4_K_M",
                "engine": "llama.cpp",
                "tensorOverrides": {bad_pattern: 8},
            }
        )
    assert exc_info.value.code == "override_pattern_invalid"
    assert exc_info.value.status == 422


def test_quantization_create_given_non_gguf_method_rejects_with_code() -> None:
    with pytest.raises(UnprocessableError) as exc_info:
        QuantizationCreate.model_validate(
            {
                "sourceModel": "org/m",
                "method": "fp8",
                "format": "FP8",
                "engine": "vllm",
                "tensorOverrides": {r"blk\.0\.": 8},
            }
        )
    assert exc_info.value.code == "overrides_not_supported"
    assert exc_info.value.status == 422


def test_quantization_create_given_more_than_512_overrides_rejects() -> None:
    too_many = {rf"blk\.{i}\.": 8 for i in range(513)}
    with pytest.raises(ValidationError):
        QuantizationCreate.model_validate(
            {
                "sourceModel": "org/m",
                "method": "gguf",
                "format": "Q4_K_M",
                "engine": "llama.cpp",
                "tensorOverrides": too_many,
            }
        )


def test_recipe_hash_given_overrides_differs_and_unchanged_without_them() -> None:
    base = Recipe(source_model="org/m", method="gguf", format="Q4_K_M")
    with_empty = Recipe(
        source_model="org/m", method="gguf", format="Q4_K_M", tensor_overrides={}
    )
    with_overrides = Recipe(
        source_model="org/m",
        method="gguf",
        format="Q4_K_M",
        tensor_overrides={r"token_embd\.weight": 8, r"blk\.2\.": 3},
    )

    assert base.hash() == with_empty.hash()
    assert base.hash() != with_overrides.hash()


def test_gguf_plugin_given_tensor_overrides_passes_tensor_type_flags_in_order(
    tmp_path: Path,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "model.safetensors").write_bytes(bytes(1600))
    (source / "calibration.txt").write_text("hello", encoding="utf-8")

    runner = FakeRunner()
    tools = LlamaCppTools(
        python="python",
        convert_script=Path("llama.cpp/convert_hf_to_gguf.py"),
        quantize=Path("llama.cpp/llama-quantize"),
        imatrix=Path("llama.cpp/llama-imatrix"),
    )
    plugin = GgufQuantizer(
        tools,
        runner,
        tmp_path / "work",
        resolve_source=lambda _model: source,
        resolve_dataset=lambda _name: source / "calibration.txt",
    )
    overrides = {
        r"token_embd\.weight": 8,
        r"blk\.3\.(?!attn_v\.|attn_output\.)": 3,
        r"output\.weight": 16,
    }
    recipe = Recipe(
        source_model="org/m",
        method="gguf",
        format="Q4_K_M",
        tensor_overrides=overrides,
    )

    plugin.execute(recipe, cast(JobContext, FakeJob()))

    quantize_argv = runner.calls[-1]
    assert Path(quantize_argv[0]).name == "llama-quantize"
    pairs = [
        quantize_argv[i + 1]
        for i, arg in enumerate(quantize_argv)
        if arg == "--tensor-type"
    ]
    assert pairs == [
        rf"token_embd\.weight={BITS_TO_GGUF_TYPE[8]}",
        rf"blk\.3\.(?!attn_v\.|attn_output\.)={BITS_TO_GGUF_TYPE[3]}",
        rf"output\.weight={BITS_TO_GGUF_TYPE[16]}",
    ]


# --- Route / API tests (need Core + Lab PostgreSQL test DBs) ---


@pytest.fixture
def capturing_plugin(data_dir: Path) -> _CapturingGgufQuantizer:  # noqa: F811
    return _CapturingGgufQuantizer(data_dir / "artifacts")


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
    capturing_plugin: _CapturingGgufQuantizer,
) -> Iterator[Flask]:
    plugins = PluginRegistry()
    plugins.register(capturing_plugin)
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
        quantizers=plugins,
    )


@pytest.fixture(autouse=True)
def clean_tables(lab_url: str) -> None:  # noqa: F811
    async def _clean() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(
                text(
                    "TRUNCATE layer_analyses, quantization_runs,"
                    " calibration_sets, artifacts"
                )
            )
            await s.commit()

    run(_clean())


def _insert_analysis(
    lab_url_: str,
    owner_id: uuid.UUID,
    contributions: list[float],
) -> uuid.UUID:
    analysis_id = uuid.uuid4()

    async def _insert() -> None:
        async with build_lab_sessionmaker(lab_url_)() as s:
            s.add(
                LayerAnalysis(
                    id=analysis_id,
                    owner_id=owner_id,
                    artifact_id=uuid.uuid4(),
                    calibration_set_id=uuid.uuid4(),
                    tokens=64,
                    layers=[
                        {
                            "layer": i,
                            "contribution": value,
                            "expert_frequency": None,
                        }
                        for i, value in enumerate(contributions)
                    ],
                    config_hash=analysis_id.hex + "0" * 32,
                )
            )
            await s.commit()

    run(_insert())
    return analysis_id


def test_create_mixed_plan_without_session_returns_401(
    client: FlaskClient,
) -> None:
    csrf = client.get("/api/auth/csrf").get_json()["csrfToken"]
    res = client.post(
        URL,
        json={"analysisId": str(uuid.uuid4()), "baseBits": 4},
        headers={"X-CSRF-Token": csrf},
    )
    assert res.status_code == 401


def test_create_mixed_plan_without_csrf_returns_403(
    client: FlaskClient,
    login: LoginFactory,
) -> None:
    login()
    res = client.post(
        URL,
        json={"analysisId": str(uuid.uuid4()), "baseBits": 4},
    )
    assert res.status_code == 403


def test_create_mixed_plan_given_unknown_analysis_returns_404(
    client: FlaskClient,
    login: LoginFactory,
) -> None:
    user = login()
    res = client.post(
        URL,
        json={"analysisId": str(uuid.uuid4()), "baseBits": 4},
        headers=user.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "analysis_not_found"


def test_create_mixed_plan_given_other_owners_analysis_returns_404(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
) -> None:
    user_a = login()
    analysis_id = _insert_analysis(lab_url, user_a.user_id, [0.1, 0.2, 0.3, 0.4])

    user_b = login()
    res = client.post(
        URL,
        json={"analysisId": str(analysis_id), "baseBits": 4},
        headers=user_b.headers,
    )
    assert res.status_code == 404
    assert res.get_json()["detail"]["code"] == "analysis_not_found"


def test_create_mixed_plan_given_small_analysis_returns_409(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
) -> None:
    user = login()
    analysis_id = _insert_analysis(lab_url, user.user_id, [0.1, 0.2, 0.3])

    res = client.post(
        URL,
        json={"analysisId": str(analysis_id), "baseBits": 4},
        headers=user.headers,
    )
    assert res.status_code == 409
    assert res.get_json()["detail"]["code"] == "analysis_too_small"


def test_create_mixed_plan_given_invalid_body_returns_422(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
) -> None:
    user = login()
    analysis_id = _insert_analysis(lab_url, user.user_id, [0.1, 0.2, 0.3, 0.4])

    for bad_body in (
        {"analysisId": str(analysis_id)},  # missing baseBits
        {"analysisId": str(analysis_id), "baseBits": 7},  # invalid enum
        {"analysisId": str(analysis_id), "baseBits": 4, "lowSharePercent": 4},
        {"analysisId": str(analysis_id), "baseBits": 4, "lowSharePercent": 51},
        {"analysisId": str(analysis_id), "baseBits": 4, "sensitiveBits": 4},
        {"analysisId": str(analysis_id), "baseBits": 4, "extraField": True},
    ):
        res = client.post(URL, json=bad_body, headers=user.headers)
        assert res.status_code == 422
        assert isinstance(res.get_json()["detail"], list)

    res_low = client.post(
        URL,
        json={"analysisId": str(analysis_id), "baseBits": 4, "lowBits": 4},
        headers=user.headers,
    )
    assert res_low.status_code == 422
    assert res_low.get_json()["detail"]["code"] == "invalid_low_bits"


def test_create_mixed_plan_given_valid_analysis_returns_200_matching_contract(
    client: FlaskClient,
    login: LoginFactory,
    lab_url: str,  # noqa: F811
) -> None:
    user = login()
    analysis_id = _insert_analysis(
        lab_url, user.user_id, [0.01, 0.8, 0.2, 0.5, 0.7, 0.1, 0.6, 0.02]
    )

    res = client.post(
        URL,
        json={"analysisId": str(analysis_id), "baseBits": 4},
        headers=user.headers,
    )
    assert res.status_code == 200
    body = res.get_json()

    spec = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    required_plan = set(spec["components"]["schemas"]["MixedPlan"]["required"])
    required_rule = set(spec["components"]["schemas"]["MixedRule"]["required"])
    assert set(body.keys()) == required_plan
    assert body["analysisId"] == str(analysis_id)
    assert body["layers"] == 8
    assert body["baseBits"] == 4
    assert body["estimatedBitsPerWeight"] == 5.16
    assert len(body["rules"]) == 8
    for rule in body["rules"]:
        assert set(rule.keys()) == required_rule
        assert rule["reason"] in {"sensitive", "low_contribution"}


def test_start_quantization_route_given_overrides_validates_and_copies_to_recipe(
    client: FlaskClient,
    login: LoginFactory,
) -> None:
    user = login()

    bad_bits = client.post(
        QUANTIZE_URL,
        json={
            "sourceModel": "org/m",
            "method": "gguf",
            "format": "Q4_K_M",
            "engine": "llama.cpp",
            "tensorOverrides": {r"blk\.0\.": 7},
        },
        headers=user.headers,
    )
    assert bad_bits.status_code == 422
    assert bad_bits.get_json()["detail"]["code"] == "override_bits_unsupported"

    bad_method = client.post(
        QUANTIZE_URL,
        json={
            "sourceModel": "org/m",
            "method": "fp8",
            "format": "FP8",
            "engine": "vllm",
            "tensorOverrides": {r"blk\.0\.": 8},
        },
        headers=user.headers,
    )
    assert bad_method.status_code == 422
    assert bad_method.get_json()["detail"]["code"] == "overrides_not_supported"

    ok_base = client.post(
        QUANTIZE_URL,
        json={
            "sourceModel": "org/m",
            "method": "gguf",
            "format": "Q4_K_M",
            "engine": "llama.cpp",
        },
        headers=user.headers,
    )
    assert ok_base.status_code == 202

    ok_mixed = client.post(
        QUANTIZE_URL,
        json={
            "sourceModel": "org/m",
            "method": "gguf",
            "format": "Q4_K_M",
            "engine": "llama.cpp",
            "tensorOverrides": {r"token_embd\.weight": 8, r"blk\.2\.": 3},
        },
        headers=user.headers,
    )
    assert ok_mixed.status_code == 202

    runs = client.get(QUANTIZE_URL).get_json()["items"]
    assert len(runs) == 2
    assert runs[0]["recipeHash"] != runs[1]["recipeHash"]
