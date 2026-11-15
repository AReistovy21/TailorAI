"""HTTP routes of roles and the permission catalogue."""

from flask import Blueprint, Response, jsonify, request
from pydantic import BaseModel

from app.core.errors import NotFoundError
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.suite import get_suite_session
from app.suite.access.decorators import require_permission
from app.suite.roles import service
from app.suite.roles.schemas import (
    PermissionList,
    PermissionRead,
    RoleCreate,
    RoleList,
    RoleRead,
    RoleUpdate,
)

blueprint = Blueprint("suite_roles", __name__, url_prefix="/api/suite")
ROLES_MANAGE = "roles:manage"


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(model.model_dump(mode="json", by_alias=True)), status


@blueprint.get("/permissions")
@require_permission(ROLES_MANAGE)
async def list_permissions() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_suite_session() as session:
        rows, total = await service.list_permissions(session, page.limit, page.offset)
        items = [PermissionRead.model_validate(row) for row in rows]
    return _json(PermissionList(items=items, total=total))


@blueprint.get("/roles")
@require_permission(ROLES_MANAGE)
async def list_roles() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_suite_session() as session:
        rows, total = await service.list_roles(session, page.limit, page.offset)
        items = [RoleRead.model_validate(row) for row in rows]
    return _json(RoleList(items=items, total=total))


@blueprint.post("/roles")
@require_permission(ROLES_MANAGE)
async def create_role() -> tuple[Response, int]:
    data = parse(RoleCreate, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        role = await service.create_role(session, data)
        return _json(RoleRead.model_validate(role), 201)


@blueprint.get("/roles/<roleId>")
@require_permission(ROLES_MANAGE)
async def get_role(roleId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    role_id = parse_uuid(roleId, "roleId")
    async with get_suite_session() as session:
        role = await service.get_role(session, role_id)
        if role is None:
            raise NotFoundError("role_not_found", "Role not found")
        return _json(RoleRead.model_validate(role))


@blueprint.patch("/roles/<roleId>")
@require_permission(ROLES_MANAGE)
async def update_role(roleId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    role_id = parse_uuid(roleId, "roleId")
    data = parse(RoleUpdate, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        role = await service.update_role(session, role_id, data)
        return _json(RoleRead.model_validate(role))


@blueprint.delete("/roles/<roleId>")
@require_permission(ROLES_MANAGE)
async def delete_role(roleId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    role_id = parse_uuid(roleId, "roleId")
    async with get_suite_session() as session:
        await service.delete_role(session, role_id)
    return "", 204
