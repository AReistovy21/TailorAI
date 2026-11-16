"""Cloud price connector: parsing, normalization, reliability filter and median."""

import io
import json
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

import pytest

from app.fit.cloud_prices.client import (
    CloudSourceError,
    RunPodSource,
    VastAiSource,
    parse_runpod_offers,
    parse_vast_offers,
)
from app.fit.cloud_prices.schemas import GpuPrice, RawOffer
from app.fit.cloud_prices.service import (
    DEFAULT_GPU_NAMES_PATH,
    NameTable,
    collect_prices,
    load_name_table,
    price_offers,
)
from app.fit.recommend.config import FitPipelineConfig
from app.fit.recommend.gpu_catalog import GpuCatalog

FIXTURES = Path(__file__).parent / "fixtures"
CATALOG = GpuCatalog.load(Path(__file__).parents[2] / "recommend" / "gpu_catalog.json")
NAMES: NameTable = {"vast": {"H100_SXM": "h100-sxm"}, "runpod": {"NVIDIA L4": "l4"}}


def _config(top_n: int = 5) -> FitPipelineConfig:
    return FitPipelineConfig.model_validate(
        {
            "FIT_MU_PERC": 0.15,
            "FIT_HEADROOM_MIN_GB": 1.0,
            "FIT_CONCURRENCY_FACTOR": 0.30,
            "FIT_ENGINE_OVERHEAD_MAP": {"vllm": 0.5},
            "FIT_CLOUD_MEDIAN_TOP_N": top_n,
            "FIT_CLOUD_MIN_RELIABILITY": 0.98,
            "FIT_NETWORK_LATENCY_DEFAULT_MS": 40,
            "FIT_MIN_QUALITY_THRESHOLD_MAP": {"default": 0.7},
        }
    )


def _offer(price: str, reliability: float | None = 0.99, count: int = 1) -> RawOffer:
    return RawOffer("vast", "H100_SXM", count, Decimal(price), reliability)


def _load(name: str) -> dict[str, object]:
    data: dict[str, object] = json.loads((FIXTURES / name).read_text("utf-8"))
    return data


def test_parse_vast_offers_given_fixture_skips_unusable_entries() -> None:
    offers = parse_vast_offers(_load("vast_offers.json"))

    assert [(o.cloud_gpu_name, o.gpu_count, o.hourly_price) for o in offers] == [
        ("H100_SXM", 1, Decimal("2.5")),
        ("H100_SXM", 1, Decimal("2.1")),
        ("H100_SXM", 1, Decimal("1.0")),
        ("H100_SXM", 8, Decimal("20.0")),
        ("RTX_4090", 1, Decimal("0.4")),
        ("H100_SXM", 1, Decimal("3.0")),
    ]
    assert offers[-1].reliability is None  # 99.5 is outside the documented 0..1


def test_parse_runpod_offers_given_fixture_has_no_reliability() -> None:
    offers = parse_runpod_offers(_load("runpod_gpu_types.json"))

    assert [(o.cloud_gpu_name, o.hourly_price) for o in offers] == [
        ("NVIDIA L4", Decimal("0.43")),
        ("NVIDIA H100 80GB HBM3", Decimal("2.69")),
        ("NVIDIA A30", Decimal("0.22")),
    ]
    assert all(o.reliability is None for o in offers)


def test_price_offers_given_vast_fixture_excludes_unverified_and_unmapped() -> None:
    offers = parse_vast_offers(_load("vast_offers.json"))

    prices = price_offers(offers, NAMES, _config())

    # 1.00 has reliability 0.98 (<= limit), 99.5 is unknown, RTX_4090 is unmapped.
    assert prices == [
        GpuPrice("h100-sxm", 1, Decimal("2.30"), 2),
        GpuPrice("h100-sxm", 8, Decimal("20.0"), 1),
    ]


def test_price_offers_given_more_than_n_offers_medians_the_cheapest_n() -> None:
    offers = [_offer(p) for p in ("9", "1", "2", "3", "4", "5", "8")]

    (price,) = price_offers(offers, NAMES, _config(top_n=5))

    assert price == GpuPrice("h100-sxm", 1, Decimal("3"), 5)  # median of 1,2,3,4,5


@pytest.mark.parametrize(
    ("prices", "median"),
    [(["4"], "4"), (["2", "4"], "3"), (["1", "2", "9"], "2")],
)
def test_price_offers_given_fewer_than_n_offers_medians_what_is_available(
    prices: list[str], median: str
) -> None:
    (price,) = price_offers([_offer(p) for p in prices], NAMES, _config(top_n=5))

    assert price.median_hourly_price == Decimal(median)
    assert price.offers_used == len(prices)


def test_price_offers_given_reliability_at_or_below_limit_discards_the_offer() -> None:
    offers = [_offer("1", 0.98), _offer("1", 0.5), _offer("1", None)]

    assert price_offers(offers, NAMES, _config()) == []


class BrokenSource:
    provider = "runpod"

    def fetch_offers(self) -> list[RawOffer]:
        raise CloudSourceError("provider returned HTTP 503")


class FixedSource:
    provider = "vast"

    def fetch_offers(self) -> list[RawOffer]:
        return [_offer("2")]


def test_collect_prices_given_one_failing_provider_keeps_the_other() -> None:
    result = collect_prices([BrokenSource(), FixedSource()], NAMES, _config())

    assert [p.gpu_id for p in result.prices] == ["h100-sxm"]
    assert [(f.provider, f.message) for f in result.failures] == [
        ("runpod", "provider returned HTTP 503")
    ]


def test_load_name_table_given_repository_table_maps_only_catalog_gpus() -> None:
    table = load_name_table(DEFAULT_GPU_NAMES_PATH, CATALOG)

    assert table["runpod"]["NVIDIA H100 80GB HBM3"] == "h100-sxm"


def test_load_name_table_given_unknown_catalog_gpu_fails(tmp_path: Path) -> None:
    path = tmp_path / "names.json"
    path.write_text('{"vast": {"X": "not-in-catalog"}}', encoding="utf-8")

    with pytest.raises(ValueError, match="not-in-catalog"):
        load_name_table(path, CATALOG)


def test_vast_source_given_key_sends_bearer_and_reliability_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        sent.append(request)
        return io.BytesIO(b'{"offers": []}')

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    VastAiSource("vast-key", 0.98).fetch_offers()

    (request,) = sent
    assert request.get_header("Authorization") == "Bearer vast-key"
    assert isinstance(request.data, bytes)
    assert json.loads(request.data)["reliability"] == {"gt": 0.98}


def test_runpod_source_given_http_error_never_leaks_the_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        raise urllib.error.HTTPError(request.full_url, 401, "denied", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(CloudSourceError) as error:
        RunPodSource("SECRET-KEY").fetch_offers()

    assert "SECRET-KEY" not in str(error.value)
    assert "401" in str(error.value)
