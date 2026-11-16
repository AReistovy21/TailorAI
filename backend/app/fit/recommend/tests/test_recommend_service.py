"""Step 1 VRAM filter: U_sim, required VRAM, dynamic margin, filters, paging."""

from app.core.schemas import PageQuery
from app.fit.recommend.config import FitPipelineConfig
from app.fit.recommend.schemas import RecommendPreviewRead, RecommendPreviewRequest
from app.fit.recommend.service import recommend_preview
from app.fit.recommend.snapshot import GpuOffer, ModelVariant, Snapshot

HASH = "a" * 64
# 128 KiB per token: 8192 tokens x 1 user = 1 GiB of KV cache.
KV_128K = 131072


def _config(mu: float = 0.15, headroom: float = 1.0) -> FitPipelineConfig:
    return FitPipelineConfig.model_validate(
        {
            "FIT_MU_PERC": mu,
            "FIT_HEADROOM_MIN_GB": headroom,
            "FIT_CONCURRENCY_FACTOR": 0.30,
            "FIT_ENGINE_OVERHEAD_MAP": {"vllm": 0.5},
            "FIT_CLOUD_MEDIAN_TOP_N": 5,
            "FIT_CLOUD_MIN_RELIABILITY": 0.98,
            "FIT_NETWORK_LATENCY_DEFAULT_MS": 40,
            "FIT_MIN_QUALITY_THRESHOLD_MAP": {"default": 0.7},
        }
    )


def _variant(
    model_id: str = "m-small",
    quantization: str = "fp16",
    weights_gb: float = 14.0,
    *,
    license: str = "apache-2.0",
    has_tool_calling: bool = True,
    kv: int = KV_128K,
) -> ModelVariant:
    return ModelVariant(
        model_id=model_id,
        model_name=model_id.upper(),
        license=license,
        has_tool_calling=has_tool_calling,
        engine="vllm",
        kv_cache_bytes_per_token=kv,
        quantization=quantization,
        weights_gb=weights_gb,
    )


def _offer(gpu_id: str = "l4", vram_gb: float = 24.0, count: int = 1) -> GpuOffer:
    return GpuOffer(
        gpu_id=gpu_id, gpu_name=gpu_id.upper(), vram_gb=vram_gb, gpu_count=count
    )


def _request(**overrides: object) -> RecommendPreviewRequest:
    body: dict[str, object] = {
        "departmentName": "Legale",
        "users": 10,
        "licenseType": "apache-2.0",
        "toolCallingRequired": True,
        "contextLengthTokens": 8192,
        **overrides,
    }
    return RecommendPreviewRequest.model_validate(body)


def _run(
    variants: list[ModelVariant],
    offers: list[GpuOffer],
    config: FitPipelineConfig | None = None,
    page: PageQuery | None = None,
    **request: object,
) -> RecommendPreviewRead:
    return recommend_preview(
        Snapshot(variants=variants, offers=offers, snapshot_hash=HASH),
        config or _config(),
        _request(**request),
        page or PageQuery(),
    )


def _keys(result: RecommendPreviewRead) -> list[tuple[str, str, int]]:
    return [(i.model_id, i.gpu_id, i.gpu_count) for i in result.items]


def test_recommend_preview_given_10_users_and_factor_030_uses_3_simulated_users() -> (
    None
):
    # 10 * 0.30 is 3.0000000000000004 in floating point: it must still give 3.
    result = _run([_variant()], [_offer()])

    assert result.items[0].u_sim == 3


def test_recommend_preview_given_fitting_config_returns_required_vram_and_margin() -> (
    None
):
    body = _run([_variant()], [_offer()]).model_dump(by_alias=True)

    # 14 GB weights + 3 GiB KV (3 users x 8192 tokens x 128 KiB) + 0.5 GB overhead.
    assert body["items"] == [
        {
            "modelId": "m-small",
            "modelName": "M-SMALL",
            "quantization": "fp16",
            "gpuId": "l4",
            "gpuName": "L4",
            "gpuCount": 1,
            "vramRequiredGb": 17.5,
            "vramTotalGb": 24.0,
            "marginGb": 3.6,
            "uSim": 3,
        }
    ]
    assert body["total"] == 1
    assert body["snapshotHash"] == HASH


def test_recommend_preview_given_small_gpu_uses_headroom_min_as_margin() -> None:
    # 6 GB * 0.15 = 0.9 < Headroom_min 1.0; required 2 + 1.5 + 0.5 = 4 GB.
    result = _run([_variant(weights_gb=2.0, kv=KV_128K // 2)], [_offer("edge", 6.0)])

    assert result.items[0].margin_gb == 1.0


def test_recommend_preview_given_free_vram_equal_to_margin_keeps_it() -> None:
    # 32 GB * 0.25 = 8 GB margin. 20.5 + 3 KV + 0.5 = 24 required leaves exactly
    # 8 free (kept); 21.5 weights leaves 7 free (dropped).
    config = _config(mu=0.25)
    kept = _run([_variant(weights_gb=20.5)], [_offer("v", 32.0)], config)
    dropped = _run([_variant(weights_gb=21.5)], [_offer("v", 32.0)], config)

    assert kept.total == 1
    assert dropped.total == 0


def test_recommend_preview_given_multi_gpu_counts_overhead_per_gpu() -> None:
    item = _run([_variant()], [_offer(count=2)]).items[0]

    assert item.vram_required_gb == 18.0
    assert item.vram_total_gb == 48.0


def test_recommend_preview_given_license_and_tool_calling_filters_excludes_models() -> (
    None
):
    variants = [
        _variant("m-llama", license="llama"),
        _variant("m-notools", has_tool_calling=False),
        _variant("m-ok"),
    ]

    with_tools = _run(variants, [_offer()])
    without_tools = _run(variants, [_offer()], toolCallingRequired=False)

    assert [i.model_id for i in with_tools.items] == ["m-ok"]
    assert [i.model_id for i in without_tools.items] == ["m-notools", "m-ok"]


def test_recommend_preview_given_too_big_model_returns_empty_list() -> None:
    body = _run([_variant(weights_gb=70.0)], [_offer("a100", 80.0)])

    assert body.model_dump(by_alias=True) == {
        "items": [],
        "total": 0,
        "snapshotHash": HASH,
    }


def test_recommend_preview_orders_by_model_then_gpu_and_pages() -> None:
    variants = [_variant("m-b", "int4", 4.0), _variant("m-a", "int4", 4.0)]
    offers = [_offer("l4", 24.0, 2), _offer("a100", 80.0, 1), _offer("l4", 24.0, 1)]

    full = _run(variants, offers)
    page = _run(variants, offers, page=PageQuery(limit=2, offset=1))

    assert _keys(full) == [
        ("m-a", "a100", 1),
        ("m-a", "l4", 1),
        ("m-a", "l4", 2),
        ("m-b", "a100", 1),
        ("m-b", "l4", 1),
        ("m-b", "l4", 2),
    ]
    assert _keys(page) == [("m-a", "l4", 1), ("m-a", "l4", 2)]
    assert page.total == 6
