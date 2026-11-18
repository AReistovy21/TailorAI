"""HTTP routes of the model catalog."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import parse_query
from app.lab.catalog import service
from app.lab.catalog.families import FAMILIES
from app.lab.catalog.schemas import (
    CatalogModelList,
    CatalogQuery,
    FamilyList,
    FamilyRead,
)
from app.lab.hf_connector.client import HubSearchClient

blueprint = Blueprint("lab_catalog", __name__, url_prefix="/api/lab/catalog")


@blueprint.get("/families")
@require_login
async def list_families() -> Response:
    items = [FamilyRead.from_domain(f) for f in FAMILIES.values()]
    return jsonify(FamilyList(items=items, total=len(items)).model_dump(by_alias=True))


@blueprint.get("/models")
@require_login
async def list_models() -> Response:
    query = parse_query(CatalogQuery, request.args)
    client: HubSearchClient = current_app.extensions["lab_hub_client"]
    page = service.search_catalog(
        client,
        query.family,
        q=query.q,
        gated=query.gated,
        limit=query.limit,
        offset=query.offset,
    )
    return jsonify(CatalogModelList.from_domain(page).model_dump(by_alias=True))
