"""HTTP route that registers a custom engine."""

from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import Field, field_validator

from app.core.auth.guard import require_login
from app.core.schemas import ApiModel, parse
from app.lab.engines.custom import service
from app.lab.engines.custom.store import CustomEngineStore
from app.lab.engines.registry import EngineRegistry
from app.lab.engines.schemas import EngineRead
from app.lab.engines.snapshots import SnapshotStore

blueprint = Blueprint("lab_custom_engines", __name__, url_prefix="/api/lab/engines")


class CustomEngineCreate(ApiModel):
    directory: str = Field(min_length=1, max_length=1000)

    @field_validator("directory")
    @classmethod
    def _absolute(cls, value: str) -> str:
        if not Path(value).is_absolute():
            raise ValueError("must be an absolute path")
        return value


@blueprint.post("/custom")
@require_login
async def register_custom_engine() -> tuple[Response, int]:
    data = parse(CustomEngineCreate, request.get_json(silent=True), "body")
    registry: EngineRegistry = current_app.extensions["lab_engines"]
    data_dir: Path = current_app.extensions["lab_data_dir"]
    spec = service.register_custom_engine(
        registry,
        CustomEngineStore(data_dir),
        SnapshotStore(data_dir),
        Path(data.directory),
    )
    body = EngineRead.from_domain(spec, installed=registry.is_installed(spec.name))
    return jsonify(body.model_dump(by_alias=True)), 201
