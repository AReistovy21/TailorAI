"""API schemas for the D3 container sandbox status endpoint."""

from __future__ import annotations

from uuid import UUID

from app.core.schemas import ApiModel
from app.lab.sandbox.service import ContainerRuntime, SandboxStatus


class SandboxQuery(ApiModel):
    """Query parameters for `GET /api/lab/sandbox`."""

    machine_id: UUID | None = None


class SandboxStatusRead(ApiModel):
    """Response shape matching `SandboxStatus` in `contracts/P8.1.openapi.json`."""

    available: bool
    runtime: ContainerRuntime | None
    image_present: bool
    rootless: bool
    reason: str | None

    @classmethod
    def from_domain(cls, status: SandboxStatus) -> SandboxStatusRead:
        """Build the API schema from the domain status object."""
        return cls(
            available=status.available,
            runtime=status.runtime,
            image_present=status.image_present,
            rootless=status.rootless,
            reason=status.reason,
        )
