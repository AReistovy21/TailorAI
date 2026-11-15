"""HTTP routes of Suite groups and group members."""

from flask import Blueprint, Response, jsonify, request
from pydantic import BaseModel

from app.core.errors import NotFoundError
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.suite import get_suite_session
from app.suite.access.decorators import require_permission
from app.suite.groups import service
from app.suite.groups.schemas import (
    GroupCreate,
    GroupList,
    GroupMemberAdd,
    GroupUpdate,
)

blueprint = Blueprint("suite_groups", __name__, url_prefix="/api/suite")
GROUPS_MANAGE = "groups:manage"


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(model.model_dump(mode="json", by_alias=True)), status


@blueprint.get("/groups")
@require_permission(GROUPS_MANAGE)
async def list_groups() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_suite_session() as session:
        items, total = await service.list_groups(session, page.limit, page.offset)
    return _json(GroupList(items=items, total=total))


@blueprint.post("/groups")
@require_permission(GROUPS_MANAGE)
async def create_group() -> tuple[Response, int]:
    data = parse(GroupCreate, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        group = await service.create_group(session, data)
    return _json(group, 201)


@blueprint.get("/groups/<groupId>")
@require_permission(GROUPS_MANAGE)
async def get_group(groupId: str) -> tuple[Response, int]:  # noqa: N803
    group_id = parse_uuid(groupId, "groupId")
    async with get_suite_session() as session:
        group = await service.get_group(session, group_id)
        if group is None:
            raise NotFoundError("group_not_found", "Group not found")
        detail = service.to_group_detail_read(group)
    return _json(detail)


@blueprint.patch("/groups/<groupId>")
@require_permission(GROUPS_MANAGE)
async def update_group(groupId: str) -> tuple[Response, int]:  # noqa: N803
    group_id = parse_uuid(groupId, "groupId")
    data = parse(GroupUpdate, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        group = await service.update_group(session, group_id, data)
    return _json(group)


@blueprint.delete("/groups/<groupId>")
@require_permission(GROUPS_MANAGE)
async def delete_group(groupId: str) -> tuple[str, int]:  # noqa: N803
    group_id = parse_uuid(groupId, "groupId")
    async with get_suite_session() as session:
        await service.delete_group(session, group_id)
    return "", 204


@blueprint.post("/groups/<groupId>/members")
@require_permission(GROUPS_MANAGE)
async def add_group_member(groupId: str) -> tuple[Response, int]:  # noqa: N803
    group_id = parse_uuid(groupId, "groupId")
    data = parse(GroupMemberAdd, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        group = await service.add_group_member(session, group_id, data.user_id)
    return _json(group)


@blueprint.delete("/groups/<groupId>/members/<userId>")
@require_permission(GROUPS_MANAGE)
async def remove_group_member(
    groupId: str,  # noqa: N803
    userId: str,  # noqa: N803
) -> tuple[str, int]:
    group_id = parse_uuid(groupId, "groupId")
    user_id = parse_uuid(userId, "userId")
    async with get_suite_session() as session:
        await service.remove_group_member(session, group_id, user_id)
    return "", 204
