"""HTTP routes of the model catalog."""

from flask import Blueprint, Response, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse_query
from app.lab.catalog import service
from app.lab.catalog.errors import InvalidModelConfigError
from app.lab.catalog.families import FAMILIES
from app.lab.catalog.schemas import (
    CatalogModelList,
    CatalogQuery,
    FamilyList,
    FamilyRead,
    ModelRequirementsRead,
    RequirementsQuery,
)
from app.lab.hf_connector.client import HubClient, HubSearchClient
from app.lab.hf_connector.service import InvalidConfigError
from app.lab.hf_connector.user_client import hub_client_for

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
    client: HubSearchClient = await hub_client_for(current_user().user_id)
    page = service.search_catalog(
        client,
        query.family,
        q=query.q,
        gated=query.gated,
        limit=query.limit,
        offset=query.offset,
    )
    return jsonify(CatalogModelList.from_domain(page).model_dump(by_alias=True))


@blueprint.get("/requirements")
@require_login
async def get_requirements() -> Response:
    query = parse_query(RequirementsQuery, request.args)
    client: HubClient = await hub_client_for(current_user().user_id)
    try:
        result = service.read_requirements(client, query.model_id)
    except InvalidConfigError:
        raise InvalidModelConfigError() from None
    return jsonify(ModelRequirementsRead.from_domain(result).model_dump(by_alias=True))
