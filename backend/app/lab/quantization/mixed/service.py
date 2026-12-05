"""Pure mixed precision planner and owner-isolated plan loader."""

from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, UnprocessableError
from app.lab.quantization.layers import service as layers_service
from app.lab.quantization.layers.schemas import LayerContribution
from app.lab.quantization.mixed.schemas import MixedPlan, MixedPlanCreate, MixedRule

# Rough estimate: attention v and o projections represent 1/8 of a block's weights.
ATTN_VO_SHARE: float = 0.125
MIN_BLOCKS: int = 4


class PlanRule(Protocol):
    """Rule that emits per-tensor precision overrides for a layer analysis."""

    def apply(
        self,
        layers: list[LayerContribution],
        request: MixedPlanCreate,
        low_bits: int,
    ) -> list[MixedRule]:
        """Return the ordered rules produced by this strategy."""
        ...


class SensitiveTensors:
    """Keep embeddings, output head, first/last blocks and attn v/o at sensitiveBits."""

    def apply(
        self,
        layers: list[LayerContribution],
        request: MixedPlanCreate,
        low_bits: int,
    ) -> list[MixedRule]:
        bits = request.sensitive_bits
        first = layers[0].layer
        last = layers[-1].layer
        return [
            MixedRule(
                pattern=r"^token_embd\.weight$",
                bits=bits,
                reason="sensitive",
                layer=None,
            ),
            MixedRule(
                pattern=r"^output\.weight$", bits=bits, reason="sensitive", layer=None
            ),
            MixedRule(
                pattern=rf"^blk\.{first}\.", bits=bits, reason="sensitive", layer=first
            ),
            MixedRule(
                pattern=rf"^blk\.{last}\.", bits=bits, reason="sensitive", layer=last
            ),
            MixedRule(
                pattern=r"^blk\.\d+\.attn_v\.weight$",
                bits=bits,
                reason="sensitive",
                layer=None,
            ),
            MixedRule(
                pattern=r"^blk\.\d+\.attn_output\.weight$",
                bits=bits,
                reason="sensitive",
                layer=None,
            ),
        ]


class LowContributionBlocks:
    """Lower precision on the middle blocks with the smallest layer contribution."""

    def apply(
        self,
        layers: list[LayerContribution],
        request: MixedPlanCreate,
        low_bits: int,
    ) -> list[MixedRule]:
        k = max(1, round(len(layers) * request.low_share_percent / 100))
        middle = layers[1:-1]
        chosen = sorted(middle, key=lambda item: (item.contribution, item.layer))[:k]
        return [
            MixedRule(
                # Negative lookahead keeps the rule order-independent in llama.cpp.
                pattern=rf"^blk\.{item.layer}\.(?!attn_v\.|attn_output\.)",
                bits=low_bits,
                reason="low_contribution",
                layer=item.layer,
            )
            for item in chosen
        ]


RULES: tuple[PlanRule, ...] = (SensitiveTensors(), LowContributionBlocks())


def _resolve_low_bits(request: MixedPlanCreate) -> int:
    low_bits = (
        request.low_bits
        if request.low_bits is not None
        else max(2, request.base_bits - 1)
    )
    if low_bits >= request.base_bits:
        raise UnprocessableError(
            "invalid_low_bits",
            "lowBits must be strictly below baseBits.",
        )
    return low_bits


def _estimate_bits_per_weight(
    layers: list[LayerContribution],
    rules: list[MixedRule],
    base_bits: int,
    sensitive_bits: int,
) -> float:
    sensitive_blocks = {
        rule.layer
        for rule in rules
        if rule.reason == "sensitive" and rule.layer is not None
    }
    low_block_bits = {
        rule.layer: rule.bits
        for rule in rules
        if rule.reason == "low_contribution" and rule.layer is not None
    }
    total = 0.0
    for item in layers:
        if item.layer in sensitive_blocks:
            rest_bits = sensitive_bits
        elif item.layer in low_block_bits:
            rest_bits = low_block_bits[item.layer]
        else:
            rest_bits = base_bits
        total += (1.0 - ATTN_VO_SHARE) * rest_bits + ATTN_VO_SHARE * sensitive_bits
    return round(total / len(layers), 2)


def build_plan(layers: list[LayerContribution], request: MixedPlanCreate) -> MixedPlan:
    """Compute a mixed precision plan from sorted layer contributions."""
    low_bits = _resolve_low_bits(request)
    if len(layers) < MIN_BLOCKS:
        raise ConflictError(
            "analysis_too_small",
            "Layer analysis must have at least 4 blocks.",
        )
    ordered = sorted(layers, key=lambda item: item.layer)
    rules: list[MixedRule] = []
    for strategy in RULES:
        rules.extend(strategy.apply(ordered, request, low_bits))

    tensor_overrides: dict[str, int] = {}
    for rule in rules:
        if rule.pattern not in tensor_overrides:
            tensor_overrides[rule.pattern] = rule.bits

    estimated = _estimate_bits_per_weight(
        ordered, rules, request.base_bits, request.sensitive_bits
    )
    return MixedPlan(
        analysis_id=request.analysis_id,
        layers=len(ordered),
        base_bits=request.base_bits,
        tensor_overrides=tensor_overrides,
        rules=rules,
        estimated_bits_per_weight=estimated,
    )


async def create_mixed_plan(
    session: AsyncSession, owner_id: UUID, request: MixedPlanCreate
) -> MixedPlan:
    """Load the caller's layer analysis via P5.2 and build a mixed precision plan."""
    _resolve_low_bits(request)
    analysis = await layers_service.get_analysis(session, owner_id, request.analysis_id)
    return build_plan(analysis.layers, request)
