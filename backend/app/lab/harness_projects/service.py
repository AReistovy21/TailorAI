"""Harness projects of one user and their folders."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, DomainError, NotFoundError
from app.lab.downloads.paths import UnsafePathError
from app.lab.harness_projects import folders
from app.lab.harness_projects.models import HarnessProject
from app.lab.harness_projects.schemas import ProjectCreate
from app.lab.inference_profiles import service as profiles


class UnsupportedMediaError(DomainError):
    status = 415


async def _check_profile(
    session: AsyncSession, owner_id: UUID, profile_id: UUID | None
) -> None:
    if profile_id is None:
        return
    try:
        await profiles.get_profile(session, owner_id, profile_id)
    except NotFoundError as error:
        raise NotFoundError(
            "inference_profile_not_found", "Inference profile not found."
        ) from error


DownloadCheck = Callable[[UUID], Awaitable[bool]]


async def _check_download(check: DownloadCheck, download_id: UUID | None) -> None:
    if download_id is not None and not await check(download_id):
        raise NotFoundError("model_download_not_found", "Model download not found.")


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "project_name_taken", "You already have a project with this name."
        ) from error


async def create_project(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    data: ProjectCreate,
    download_exists: DownloadCheck,
) -> HarnessProject:
    await _check_profile(session, owner_id, data.inference_profile_id)
    await _check_download(download_exists, data.model_download_id)
    project = HarnessProject(
        owner_id=owner_id,
        name=data.name,
        inference_profile_id=data.inference_profile_id,
        model_download_id=data.model_download_id,
        source=data.source.model_dump(mode="json") if data.source else None,
        plugins=[p.model_dump(by_alias=True) for p in data.plugins],
    )
    session.add(project)
    try:
        await session.flush()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "project_name_taken", "You already have a project with this name."
        ) from error
    try:
        folders.create_folders(data_dir, project.id)
        await session.commit()
    except BaseException:
        folders.remove_folders(data_dir, project.id)
        await session.rollback()
        raise
    await session.refresh(project)
    return project


async def get_project(
    session: AsyncSession, owner_id: UUID, project_id: UUID
) -> HarnessProject:
    project = await session.scalar(
        select(HarnessProject).where(
            HarnessProject.id == project_id, HarnessProject.owner_id == owner_id
        )
    )
    if project is None:
        raise NotFoundError("project_not_found", "Project not found.")
    return project


async def list_projects(
    session: AsyncSession, owner_id: UUID, limit: int, offset: int
) -> tuple[list[HarnessProject], int]:
    total = await session.scalar(
        select(func.count())
        .select_from(HarnessProject)
        .where(HarnessProject.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(HarnessProject)
        .where(HarnessProject.owner_id == owner_id)
        .order_by(HarnessProject.created_at.desc(), HarnessProject.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def update_project(
    session: AsyncSession,
    owner_id: UUID,
    project_id: UUID,
    changes: dict[str, Any],
    download_exists: DownloadCheck,
) -> HarnessProject:
    project = await get_project(session, owner_id, project_id)
    await _check_profile(session, owner_id, changes.get("inference_profile_id"))
    await _check_download(download_exists, changes.get("model_download_id"))
    for field, value in changes.items():
        if field == "plugins":
            value = [p.model_dump(by_alias=True) for p in value]
        elif field == "source" and value is not None:
            value = value.model_dump(mode="json")
        setattr(project, field, value)
    await _commit(session)
    await session.refresh(project)
    return project


async def delete_project(
    session: AsyncSession, data_dir: Path, owner_id: UUID, project_id: UUID
) -> None:
    project = await get_project(session, owner_id, project_id)
    try:
        folders.remove_folders(data_dir, project.id)
    except OSError as error:
        raise ConflictError(
            "project_delete_failed", "The project folders could not be removed."
        ) from error
    await session.delete(project)
    await session.commit()


async def list_files(
    session: AsyncSession, data_dir: Path, owner_id: UUID, project_id: UUID, area: str
) -> tuple[list[tuple[str, bool, int]], bool]:
    project = await get_project(session, owner_id, project_id)
    return folders.list_files(folders.area_dir(data_dir, project.id, area))


async def read_file(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    area: str,
    relative: str,
) -> tuple[str, int, bool]:
    project = await get_project(session, owner_id, project_id)
    root = folders.area_dir(data_dir, project.id, area)
    try:
        path = folders.safe_file(root, relative)
        return folders.read_text(root, path)
    except (UnsafePathError, OSError) as error:
        raise NotFoundError("file_not_found", "File not found.") from error
    except folders.NotTextError as error:
        raise UnsupportedMediaError(
            "file_not_text", "Only text files can be shown."
        ) from error
