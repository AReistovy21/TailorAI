"""Step 1 VRAM filter: which model + GPU combinations fit a department."""

import math

from app.core.schemas import PageQuery
from app.fit.recommend.config import FitPipelineConfig
from app.fit.recommend.schemas import (
    RecommendedConfiguration,
    RecommendPreviewRead,
    RecommendPreviewRequest,
)
from app.fit.recommend.snapshot import GpuOffer, ModelVariant, Snapshot

BYTES_PER_GB = 1024**3
# Results are reported and compared at 10 MB precision, so float noise never
# flips the fit decision or shows up in the response.
GB_DECIMALS = 2


def simulated_users(users: int, concurrency_factor: float) -> int:
    """U_sim = ceil(users * FIT_CONCURRENCY_FACTOR), immune to float noise."""
    return math.ceil(round(users * concurrency_factor, 9))


def recommend_preview(
    snapshot: Snapshot,
    config: FitPipelineConfig,
    request: RecommendPreviewRequest,
    page: PageQuery,
) -> RecommendPreviewRead:
    """Return the page of configurations whose free VRAM covers the dynamic margin."""
    u_sim = simulated_users(request.users, config.concurrency_factor)
    variants = [v for v in snapshot.variants if _is_eligible(v, request)]
    fitting = [
        configuration
        for variant in variants
        for offer in snapshot.offers
        if (configuration := _fit(variant, offer, u_sim, request, config)) is not None
    ]
    fitting.sort(key=lambda c: (c.model_id, c.quantization, c.gpu_id, c.gpu_count))
    return RecommendPreviewRead(
        items=fitting[page.offset : page.offset + page.limit],
        total=len(fitting),
        snapshot_hash=snapshot.snapshot_hash,
    )


def _is_eligible(variant: ModelVariant, request: RecommendPreviewRequest) -> bool:
    if variant.license != request.license_type:
        return False
    return variant.has_tool_calling or not request.tool_calling_required


def _fit(
    variant: ModelVariant,
    offer: GpuOffer,
    u_sim: int,
    request: RecommendPreviewRequest,
    config: FitPipelineConfig,
) -> RecommendedConfiguration | None:
    overhead = config.engine_overhead_map.get(variant.engine)
    if overhead is None:
        raise RuntimeError(
            f"FIT_ENGINE_OVERHEAD_MAP has no entry for engine {variant.engine!r}"
        )
    kv_cache_gb = (
        variant.kv_cache_bytes_per_token * request.context_length_tokens * u_sim
    ) / BYTES_PER_GB
    required = round(
        variant.weights_gb + kv_cache_gb + overhead * offer.gpu_count, GB_DECIMALS
    )
    total = round(offer.vram_gb * offer.gpu_count, GB_DECIMALS)
    margin = round(max(total * config.mu_perc, config.headroom_min_gb), GB_DECIMALS)
    if round(total - required, GB_DECIMALS) < margin:
        return None
    return RecommendedConfiguration(
        model_id=variant.model_id,
        model_name=variant.model_name,
        quantization=variant.quantization,
        gpu_id=offer.gpu_id,
        gpu_name=offer.gpu_name,
        gpu_count=offer.gpu_count,
        vram_required_gb=required,
        vram_total_gb=total,
        margin_gb=margin,
        u_sim=u_sim,
    )
