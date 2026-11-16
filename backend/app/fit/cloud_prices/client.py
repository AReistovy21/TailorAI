"""Adapters over the RunPod (GraphQL) and Vast.ai (REST) APIs; they hold the keys."""

import json
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Protocol

from app.fit.cloud_prices.schemas import RawOffer

TIMEOUT_SECONDS = 30.0
VAST_URL = "https://console.vast.ai/api/v0/bundles"
RUNPOD_URL = "https://api.runpod.io/graphql"
VAST_MAX_OFFERS = 500
# RunPod documents lowestPrice only per requested GPU count; one GPU is priced here.
RUNPOD_QUERY = (
    "query { gpuTypes { id lowestPrice(input: {gpuCount: 1}) "
    "{ uninterruptablePrice } } }"
)

type JsonObject = dict[str, object]


class CloudSourceError(Exception):
    """A provider could not be reached or answered with an unusable response."""


class OfferSource(Protocol):
    provider: str

    def fetch_offers(self) -> list[RawOffer]:
        """The provider's current on-demand offers."""
        ...


class VastAiSource:
    provider = "vast"

    def __init__(self, api_key: str, min_reliability: float) -> None:
        self._api_key = api_key
        self._min_reliability = min_reliability

    def fetch_offers(self) -> list[RawOffer]:
        body = {
            "limit": VAST_MAX_OFFERS,
            "type": "ondemand",
            "verified": {"eq": True},
            "rentable": {"eq": True},
            "rented": {"eq": False},
            "reliability": {"gt": self._min_reliability},
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        return parse_vast_offers(_post_json(VAST_URL, body, headers))


class RunPodSource:
    provider = "runpod"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def fetch_offers(self) -> list[RawOffer]:
        # RunPod documents only the api_key query parameter for GraphQL.
        url = f"{RUNPOD_URL}?api_key={self._api_key}"
        return parse_runpod_offers(_post_json(url, {"query": RUNPOD_QUERY}, {}))


def parse_vast_offers(payload: JsonObject) -> list[RawOffer]:
    """Offers of a Vast.ai search; entries without a usable price or GPU are skipped."""
    offers: list[RawOffer] = []
    for item in _list(payload.get("offers")):
        if not isinstance(item, dict):
            continue
        name, count = item.get("gpu_name"), item.get("num_gpus")
        price = _price(item.get("dph_total"))
        if (
            not isinstance(name, str)
            or not isinstance(count, int)
            or not _is_count(count)
            or price is None
        ):
            continue
        offers.append(RawOffer("vast", name, count, price, _reliability(item)))
    return offers


def parse_runpod_offers(payload: JsonObject) -> list[RawOffer]:
    """One-GPU offers of RunPod's gpuTypes; it publishes no reliability score."""
    data = payload.get("data")
    if not isinstance(data, dict):
        raise CloudSourceError("RunPod returned an unexpected payload")
    offers: list[RawOffer] = []
    for item in _list(data.get("gpuTypes")):
        if not isinstance(item, dict):
            continue
        lowest = item.get("lowestPrice")
        price = (
            _price(lowest.get("uninterruptablePrice"))
            if isinstance(lowest, dict)
            else None
        )
        if isinstance(name := item.get("id"), str) and price is not None:
            offers.append(RawOffer("runpod", name, 1, price, None))
    return offers


def _post_json(url: str, body: JsonObject, headers: dict[str, str]) -> JsonObject:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as error:
        # Never echo the URL: RunPod's carries the key.
        raise CloudSourceError(f"provider returned HTTP {error.code}") from None
    except (OSError, ValueError):
        raise CloudSourceError("provider request failed") from None
    if not isinstance(data, dict):
        raise CloudSourceError("provider returned an unexpected payload")
    return data


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _price(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    price = Decimal(str(value))
    return price if price > 0 else None


def _reliability(item: JsonObject) -> float | None:
    """The documented 0..1 score; a value outside that range counts as unknown."""
    value = item.get("reliability")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if 0 <= value <= 1 else None
