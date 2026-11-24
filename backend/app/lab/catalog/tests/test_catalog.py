import json
import urllib.request
import uuid
from collections.abc import Sequence

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.catalog.families import FAMILIES
from app.lab.hf_connector.client import JsonObject, UrllibHubClient
from app.lab.hf_connector.errors import HubAccessError, HubError
from conftest import FakeSessionStore

TOKEN = "hf_SECRET_company_token_123"


def _hit(model_id: str, **extra: object) -> JsonObject:
    hit: JsonObject = {
        "id": model_id,
        "downloads": 10,
        "likes": 2,
        "gated": False,
        "tags": ["license:apache-2.0"],
        "lastModified": "2026-01-02T03:04:05.000Z",
    }
    hit.update(extra)
    return hit


class FakeHub:
    def __init__(
        self, hits: list[JsonObject] | None = None, error: Exception | None = None
    ) -> None:
        self.hits = hits or []
        self.error = error
        self.calls: list[dict[str, object]] = []

    def search_models(
        self,
        *,
        pipeline_tag: str | None,
        tags: Sequence[str],
        search: str | None,
        limit: int,
    ) -> list[JsonObject]:
        self.calls.append(
            {
                "pipeline_tag": pipeline_tag,
                "tags": list(tags),
                "search": search,
                "limit": limit,
            }
        )
        if self.error:
            raise self.error
        return self.hits[:limit]


def _logged_in(
    app: Flask, client: FlaskClient, store: FakeSessionStore, hub: FakeHub
) -> FlaskClient:
    app.extensions["lab_hub_client"] = hub
    client.set_cookie(SESSION_COOKIE, create_session(store, uuid.uuid4()))
    return client


@pytest.fixture
def hub() -> FakeHub:
    return FakeHub([_hit("org/a"), _hit("org/b", gated="auto"), _hit("org/c")])


@pytest.fixture
def logged_in(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, hub: FakeHub
) -> FlaskClient:
    return _logged_in(app, client, session_store, hub)


def test_families_registry_given_four_families_each_has_its_own_filter() -> None:
    assert list(FAMILIES) == ["llm", "bert", "embedding", "mdl"]
    filters = {(f.pipeline_tag, tuple(f.tags)) for f in FAMILIES.values()}
    assert len(filters) == 4


def test_list_families_given_session_returns_the_four_in_order(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get("/api/lab/catalog/families")

    assert response.status_code == 200
    body = response.get_json()
    assert [f["id"] for f in body["items"]] == ["llm", "bert", "embedding", "mdl"]
    assert body["total"] == 4
    assert all(f["label"] for f in body["items"])


@pytest.mark.parametrize(
    "path", ["/api/lab/catalog/families", "/api/lab/catalog/models?family=llm"]
)
def test_catalog_given_no_session_returns_401(client: FlaskClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_search_models_given_family_asks_the_hub_with_that_family_filter(
    logged_in: FlaskClient, hub: FakeHub
) -> None:
    logged_in.get("/api/lab/catalog/models?family=embedding")

    [call] = hub.calls
    family = FAMILIES["embedding"]
    assert call["pipeline_tag"] == family.pipeline_tag
    assert call["tags"] == list(family.tags)
    assert call["search"] is None


def test_search_models_given_q_passes_it_as_hub_search(
    logged_in: FlaskClient, hub: FakeHub
) -> None:
    logged_in.get("/api/lab/catalog/models?family=llm&q=qwen")

    assert hub.calls[0]["search"] == "qwen"


def test_search_models_maps_hits_to_camel_case_models(logged_in: FlaskClient) -> None:
    response = logged_in.get("/api/lab/catalog/models?family=llm")

    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 3
    assert body["items"][0] == {
        "id": "org/a",
        "family": "llm",
        "downloads": 10,
        "likes": 2,
        "gated": False,
        "license": "apache-2.0",
        "lastModified": "2026-01-02T03:04:05.000Z",
    }
    assert body["items"][1]["gated"] is True  # Hub value "auto"


def test_search_models_given_hit_without_license_tag_returns_null_license(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    hub = FakeHub([_hit("org/a", tags=[])])
    _logged_in(app, client, session_store, hub)

    body = client.get("/api/lab/catalog/models?family=llm").get_json()

    assert body["items"][0]["license"] is None


@pytest.mark.parametrize(
    ("gated", "expected"), [("true", ["org/b"]), ("false", ["org/a", "org/c"])]
)
def test_search_models_given_gated_filter_keeps_only_matching(
    logged_in: FlaskClient, gated: str, expected: list[str]
) -> None:
    body = logged_in.get(f"/api/lab/catalog/models?family=llm&gated={gated}").get_json()

    assert [m["id"] for m in body["items"]] == expected
    assert body["total"] == len(expected)


def test_search_models_given_limit_and_offset_returns_that_slice(
    logged_in: FlaskClient, hub: FakeHub
) -> None:
    body = logged_in.get(
        "/api/lab/catalog/models?family=llm&limit=1&offset=1"
    ).get_json()

    assert [m["id"] for m in body["items"]] == ["org/b"]
    assert hub.calls[0]["limit"] == 2  # offset + limit


@pytest.mark.parametrize(
    "query",
    [
        "",
        "family=gpt",
        "family=llm&limit=0",
        "family=llm&limit=101",
        "family=llm&offset=-1",
        "family=llm&offset=101",
        "family=llm&gated=maybe",
    ],
)
def test_search_models_given_invalid_query_returns_422(
    logged_in: FlaskClient, hub: FakeHub, query: str
) -> None:
    response = logged_in.get(f"/api/lab/catalog/models?{query}")

    assert response.status_code == 422
    assert hub.calls == []


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (HubError("Hub request failed"), "hub_unavailable"),
        (HubAccessError(401), "hub_access_denied"),
    ],
)
def test_search_models_given_hub_failure_returns_502_with_code(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    error: Exception,
    code: str,
) -> None:
    _logged_in(app, client, session_store, FakeHub(error=error))

    response = client.get("/api/lab/catalog/models?family=llm")

    assert response.status_code == 502
    assert response.get_json()["detail"]["code"] == code


class _Response:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_client_search_models_builds_encoded_url_and_hides_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> _Response:
        seen.append(request)
        return _Response(json.dumps([{"id": "org/a"}]).encode())

    monkeypatch.setattr("app.lab.hf_connector.client._OPENER.open", fake_urlopen)

    hits = UrllibHubClient(TOKEN).search_models(
        pipeline_tag="text-generation", tags=["bert", "a b"], search="q&x=1", limit=5
    )

    assert hits == [{"id": "org/a"}]
    url = seen[0].full_url
    assert url.startswith("https://huggingface.co/api/models?")
    assert "pipeline_tag=text-generation" in url
    assert "filter=bert" in url and "filter=a+b" in url
    assert "search=q%26x%3D1" in url
    assert "limit=5" in url and "sort=downloads" in url
    assert seen[0].get_header("Authorization") == f"Bearer {TOKEN}"
    assert TOKEN not in url
