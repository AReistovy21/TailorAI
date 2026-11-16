"""HTTP route of the Fit recommend-preview (Step 1 VRAM filter)."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.errors import NotAuthenticatedError
from app.core.schemas import PageQuery, parse, parse_query
from app.core.sessions import SessionStore
from app.fit.auth.csrf import FIT_SESSION_COOKIE, load_fit_session
from app.fit.recommend import service
from app.fit.recommend.config import FitPipelineConfig
from app.fit.recommend.schemas import RecommendPreviewRequest
from app.fit.recommend.snapshot import DuckDbSnapshotStore

blueprint = Blueprint("fit_recommend", __name__, url_prefix="/api/fit")


def _require_fit_session() -> None:
    store: SessionStore = current_app.extensions["suite_session_store"]
    if load_fit_session(store, request.cookies.get(FIT_SESSION_COOKIE)) is None:
        raise NotAuthenticatedError("not_authenticated", "Sign in first")


@blueprint.post("/recommend-preview")
async def recommend_preview() -> Response:
    _require_fit_session()
    page = parse_query(PageQuery, request.args)
    data = parse(RecommendPreviewRequest, request.get_json(silent=True), "body")
    snapshot_store: DuckDbSnapshotStore = current_app.extensions["fit_snapshot_store"]
    config: FitPipelineConfig = current_app.extensions["fit_pipeline_config"]
    result = service.recommend_preview(snapshot_store.load(), config, data, page)
    response = jsonify(result.model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response
