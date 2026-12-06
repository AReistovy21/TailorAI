"""Workflows of a harness project: create, read, replace, delete."""

import contextlib
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.lab.harness_projects.service import get_project
from app.lab.harness_workflows.models import (
    LIVE_STATUSES,
    HarnessWorkflow,
    HarnessWorkflowRun,
)
from app.lab.harness_workflows.schemas import WorkflowWrite
from app.lab.workflows.schema import Workflow

MAX_MESSAGE = 500


def _invalid(error: ValidationError) -> UnprocessableError:
    """A readable message from the validator texts only: no input, no stack trace."""
    parts = []
    for item in error.errors(include_input=False, include_url=False):
        where = ".".join(str(p) for p in item["loc"])
        msg = str(item["msg"]).removeprefix("Value error, ")
        parts.append(f"{where}: {msg}" if where else msg)
    return UnprocessableError("workflow_invalid", "; ".join(parts)[:MAX_MESSAGE])


def check_graph(raw: dict[str, Any]) -> dict[str, Any]:
    """The graph checked and normalized, or 422 `workflow_invalid`."""
    try:
        return Workflow.model_validate(raw).model_dump(by_alias=True, mode="json")
    except ValidationError as error:
        raise _invalid(error) from error


def _name_taken() -> ConflictError:
    return ConflictError(
        "workflow_name_taken", "This project already has a workflow with this name."
    )


async def get_workflow(
    session: AsyncSession, owner_id: UUID, project_id: UUID, workflow_id: UUID
) -> HarnessWorkflow:
    await get_project(session, owner_id, project_id)
    row = await session.scalar(
        select(HarnessWorkflow).where(
            HarnessWorkflow.id == workflow_id,
            HarnessWorkflow.project_id == project_id,
            HarnessWorkflow.owner_id == owner_id,
        )
    )
    if row is None:
        raise NotFoundError("workflow_not_found", "Workflow not found.")
    return row


async def require_no_live_run(session: AsyncSession, workflow_id: UUID) -> None:
    live = await session.scalar(
        select(HarnessWorkflowRun.id)
        .where(
            HarnessWorkflowRun.workflow_id == workflow_id,
            HarnessWorkflowRun.status.in_(LIVE_STATUSES),
        )
        .limit(1)
    )
    if live is not None:
        raise ConflictError(
            "workflow_run_active", "A run of this workflow is still live."
        )


async def require_no_live_run_in_project(
    session: AsyncSession, project_id: UUID
) -> None:
    """409 `workflow_run_active` while any run of the project is live."""
    live = await session.scalar(
        select(HarnessWorkflowRun.id)
        .where(
            HarnessWorkflowRun.project_id == project_id,
            HarnessWorkflowRun.status.in_(LIVE_STATUSES),
        )
        .limit(1)
    )
    if live is not None:
        raise ConflictError(
            "workflow_run_active", "A workflow run of this project is still live."
        )


async def create_workflow(
    session: AsyncSession, owner_id: UUID, project_id: UUID, data: WorkflowWrite
) -> HarnessWorkflow:
    await get_project(session, owner_id, project_id)
    row = HarnessWorkflow(
        owner_id=owner_id,
        project_id=project_id,
        name=data.name,
        graph=check_graph(data.graph),
    )
    session.add(row)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise _name_taken() from error
    await session.refresh(row)
    return row


async def list_workflows(
    session: AsyncSession, owner_id: UUID, project_id: UUID, limit: int, offset: int
) -> tuple[list[HarnessWorkflow], int]:
    await get_project(session, owner_id, project_id)
    where = (
        HarnessWorkflow.owner_id == owner_id,
        HarnessWorkflow.project_id == project_id,
    )
    total = await session.scalar(
        select(func.count()).select_from(HarnessWorkflow).where(*where)
    )
    rows = await session.scalars(
        select(HarnessWorkflow)
        .where(*where)
        .order_by(HarnessWorkflow.created_at.desc(), HarnessWorkflow.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def replace_workflow(
    session: AsyncSession,
    owner_id: UUID,
    project_id: UUID,
    workflow_id: UUID,
    data: WorkflowWrite,
) -> HarnessWorkflow:
    row = await get_workflow(session, owner_id, project_id, workflow_id)
    await require_no_live_run(session, row.id)
    row.name = data.name
    row.graph = check_graph(data.graph)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise _name_taken() from error
    await session.refresh(row)
    return row


async def delete_workflow(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    workflow_id: UUID,
) -> None:
    row = await get_workflow(session, owner_id, project_id, workflow_id)
    await require_no_live_run(session, row.id)
    paths = list(
        await session.scalars(
            select(HarnessWorkflowRun.events_path).where(
                HarnessWorkflowRun.workflow_id == row.id
            )
        )
    )
    await session.delete(row)  # the database removes its runs
    await session.commit()
    for relative in paths:
        with contextlib.suppress(OSError):  # a leftover file is not worth an error
            (data_dir / relative).unlink()
