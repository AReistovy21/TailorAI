"""Browse the Hub by model family."""

from app.lab.catalog.domain import CatalogModel, CatalogPage
from app.lab.catalog.errors import HubAccessDeniedError, HubUnavailableError
from app.lab.catalog.families import FAMILIES
from app.lab.hf_connector.client import HubSearchClient, JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError

LICENSE_PREFIX = "license:"


def _to_model(family_id: str, hit: JsonObject) -> CatalogModel:
    tags = hit.get("tags")
    licenses = [
        t.removeprefix(LICENSE_PREFIX)
        for t in (tags if isinstance(tags, list) else [])
        if isinstance(t, str) and t.startswith(LICENSE_PREFIX)
    ]
    downloads, likes = hit.get("downloads"), hit.get("likes")
    modified = hit.get("lastModified")
    return CatalogModel(
        id=str(hit["id"]),
        family=family_id,
        downloads=downloads if isinstance(downloads, int) else 0,
        likes=likes if isinstance(likes, int) else 0,
        gated=hit.get("gated", False) is not False,
        license=licenses[0] if licenses else None,
        last_modified=modified if isinstance(modified, str) else None,
    )


def search_catalog(
    client: HubSearchClient,
    family_id: str,
    *,
    q: str | None,
    gated: bool | None,
    limit: int,
    offset: int,
) -> CatalogPage:
    family = FAMILIES[family_id]
    try:
        hits = client.search_models(
            pipeline_tag=family.pipeline_tag,
            tags=family.tags,
            search=q or None,
            limit=offset + limit,
        )
    except HubAccessError:
        raise HubAccessDeniedError() from None
    except HubError:
        raise HubUnavailableError() from None
    models = [_to_model(family_id, hit) for hit in hits if "id" in hit]
    if gated is not None:
        models = [m for m in models if m.gated is gated]
    # shortcut: the Hub list API has no total count, so total is a lower bound;
    # upgrade with cursor paging if the UI needs real pages.
    return CatalogPage(items=models[offset : offset + limit], total=len(models))
