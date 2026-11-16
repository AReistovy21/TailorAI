"""Normalizes cloud offers to the static GPU catalog and prices each GPU by median."""

import json
import logging
import statistics
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from app.fit.cloud_prices.client import CloudSourceError, OfferSource
from app.fit.cloud_prices.schemas import (
    GpuPrice,
    PriceResult,
    RawOffer,
    SourceFailure,
)
from app.fit.recommend.config import FitPipelineConfig
from app.fit.recommend.gpu_catalog import GpuCatalog

logger = logging.getLogger(__name__)

DEFAULT_GPU_NAMES_PATH = Path(__file__).with_name("gpu_names.json")

# provider -> the provider's GPU name -> catalog gpu_id
type NameTable = dict[str, dict[str, str]]


def load_name_table(path: Path, catalog: GpuCatalog) -> NameTable:
    """Read the normalization table; every target must be a catalog GPU."""
    table: NameTable = json.loads(path.read_text(encoding="utf-8"))
    for provider, names in table.items():
        for cloud_name, gpu_id in names.items():
            if catalog.get(gpu_id) is None:
                raise ValueError(
                    f"{provider} {cloud_name!r} maps to unknown {gpu_id!r}"
                )
    return table


def collect_prices(
    sources: Sequence[OfferSource], names: NameTable, config: FitPipelineConfig
) -> PriceResult:
    """Median price per (GPU, count) over the cheapest verified offers of all sources.

    One failing provider never stops the others.
    """
    offers: list[RawOffer] = []
    failures: list[SourceFailure] = []
    for source in sources:
        try:
            offers.extend(source.fetch_offers())
        except CloudSourceError as error:
            logger.warning("Cloud price fetch failed for %s", source.provider)
            failures.append(SourceFailure(source.provider, str(error)))
    prices = price_offers(offers, names, config)
    return PriceResult(prices=prices, failures=failures)


def price_offers(
    offers: Sequence[RawOffer], names: NameTable, config: FitPipelineConfig
) -> list[GpuPrice]:
    """Drop unmapped and unverified offers, then take the median of the cheapest N."""
    grouped: dict[tuple[str, int], list[Decimal]] = defaultdict(list)
    for offer in offers:
        gpu_id = names.get(offer.provider, {}).get(offer.cloud_gpu_name)
        if gpu_id is None:
            logger.info("Unmapped %s GPU name %r", offer.provider, offer.cloud_gpu_name)
            continue
        if not _is_verified(offer, config.cloud_min_reliability):
            continue
        grouped[(gpu_id, offer.gpu_count)].append(offer.hourly_price)
    return [
        GpuPrice(gpu_id, count, _median(top), len(top))
        for (gpu_id, count), hourly in sorted(grouped.items())
        for top in [sorted(hourly)[: config.cloud_median_top_n]]
    ]


def _is_verified(offer: RawOffer, min_reliability: float) -> bool:
    """Reliability must be known and strictly above the minimum (<= is rejected)."""
    return offer.reliability is not None and offer.reliability > min_reliability


def _median(prices: list[Decimal]) -> Decimal:
    """Median over the k available prices, also when k is below the top-N size."""
    return statistics.median(prices)
