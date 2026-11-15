"""HTTP routes of Suite invitations."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.schemas import parse, parse_uuid
from app.core.settings import Settings
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, public, require_permission
from app.suite.invitations import service
from app.suite.invitations.schemas import (
    InvitationAccept,
    InvitationAccepted,
    InvitationCreate,
    InvitationCreated,
    InvitationList,
    InvitationRead,
    InvitationVerify,
)
from app.suite.users.router import USERS_MANAGE

blueprint = Blueprint("suite_invitations", __name__, url_prefix="/api/suite")


def _settings() -> Settings:
    settings: Settings = current_app.extensions["suite_settings"]
    return settings


def _build_invite_url(origin: str, raw_token: str) -> str:
    return f"{origin.rstrip('/')}/invite?token={raw_token}"


@blueprint.get("/invitations")
@require_permission(USERS_MANAGE)
async def list_invitations() -> Response:
    async with get_suite_session() as session:
        rows, total = await service.list_invitations(session)
        items = [InvitationRead.from_invitation(row) for row in rows]
        payload = InvitationList(items=items, total=total).model_dump(
            mode="json", by_alias=True
        )
        return jsonify(payload)


@blueprint.post("/users/invite")
@require_permission(USERS_MANAGE)
async def invite_user() -> tuple[Response, int]:
    data = parse(InvitationCreate, request.get_json(silent=True), "body")
    settings = _settings()
    async with get_suite_session() as session:
        invitation, raw_token = await service.create_invitation(
            session,
            data,
            invited_by_id=current_suite_user().user_id,
            ttl_hours=settings.invite_ttl_hours,
            max_users=settings.max_users,
        )
        base = InvitationRead.from_invitation(invitation)
        payload = InvitationCreated(
            **base.model_dump(),
            invite_url=_build_invite_url(settings.allowed_origin, raw_token),
            email_sent=settings.mail_enabled,
        ).model_dump(mode="json", by_alias=True)
        return jsonify(payload), 201


@blueprint.post("/invitations/<invitationId>/revoke")
@require_permission(USERS_MANAGE)
async def revoke_invitation(invitationId: str) -> Response:  # noqa: N803
    invitation_id = parse_uuid(invitationId, "invitationId")
    async with get_suite_session() as session:
        invitation = await service.revoke_invitation(session, invitation_id)
        payload = InvitationRead.from_invitation(invitation).model_dump(
            mode="json", by_alias=True
        )
        return jsonify(payload)


@blueprint.get("/invitations/verify")
@public
async def verify_invitation() -> Response:
    raw_token = request.args.get("token", "")
    async with get_suite_session() as session:
        invitation = await service.verify_invitation(session, raw_token)
        payload = InvitationVerify(
            email=invitation.email,
            role=invitation.role.name,
            expires_at=invitation.expires_at,
        ).model_dump(mode="json", by_alias=True)
        return jsonify(payload)


@blueprint.post("/invitations/accept")
@public
async def accept_invitation() -> Response:
    data = parse(InvitationAccept, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        user = await service.accept_invitation(session, data.token, data.password)
        payload = InvitationAccepted(email=user.email).model_dump(
            mode="json", by_alias=True
        )
        return jsonify(payload)
