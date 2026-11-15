"""API shapes of Suite invitations."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, ConfigDict, Field

from app.core.schemas import ApiModel, Email
from app.suite.invitations.models import Invitation
from app.suite.users.schemas import Name, _unique

InvitationStatus = Literal["pending", "accepted", "revoked", "expired"]


class InvitationCreate(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    role: Name
    groups: Annotated[list[Name], AfterValidator(_unique)] = Field(default_factory=list)


class InvitationRead(ApiModel):
    id: uuid.UUID
    email: str
    role: str
    groups: list[str]
    status: InvitationStatus
    expires_at: datetime
    created_at: datetime

    @classmethod
    def from_invitation(
        cls, invitation: Invitation, now: datetime | None = None
    ) -> "InvitationRead":
        current = now or datetime.now(UTC)
        status: InvitationStatus
        if invitation.status == "pending" and invitation.expires_at <= current:
            status = "expired"
        elif invitation.status in {"pending", "accepted", "revoked"}:
            status = invitation.status  # type: ignore[assignment]
        else:
            status = "revoked"
        return cls(
            id=invitation.id,
            email=invitation.email,
            role=invitation.role.name,
            groups=sorted(invitation.groups_json),
            status=status,
            expires_at=invitation.expires_at,
            created_at=invitation.created_at,
        )


class InvitationCreated(InvitationRead):
    invite_url: str
    email_sent: bool


class InvitationList(ApiModel):
    items: list[InvitationRead]
    total: int


class InvitationVerify(ApiModel):
    email: str
    role: str
    expires_at: datetime


class InvitationAccept(ApiModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    password: str = Field(min_length=8, max_length=128)


class InvitationAccepted(ApiModel):
    email: str
