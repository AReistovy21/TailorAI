"""The model a project asks for (its download and profile engine) against the engine."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.lab.downloads import service as downloads
from app.lab.downloads.domain import DownloadRecord
from app.lab.downloads.paths import UnsafePathError, safe_destination, safe_folder
from app.lab.downloads.store import DownloadStore
from app.lab.engines.manager.domain import (
    EngineSession,
    session_matches_profile_engine,
)
from app.lab.harness_projects.models import HarnessProject
from app.lab.inference_profiles.service import get_profile
from app.lab.workflows.engine import NodeFailure

CODE = "model_not_available"


@dataclass(frozen=True)
class ProjectModel:
    """`path` is None when the download or its files are gone."""

    engine: str | None  # the profile's engine; None: the project has no profile
    path: Path | None


def download_path(models_root: Path, record: DownloadRecord) -> Path | None:
    """Where the download lives on disk, None when unsafe or missing."""
    try:
        if record.kind == "folder":
            path = safe_folder(models_root, record.model_id)
            return path if path.is_dir() else None
        file = safe_destination(models_root, record.model_id, record.file_name)
    except UnsafePathError:
        return None
    return file if file.is_file() else None


async def project_model(
    core: AsyncSession,
    lab: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    project: HarnessProject,
) -> ProjectModel | None:
    """None when the project names no model; a deleted download gives `path=None`."""
    if project.model_download_id is None:
        return None
    engine = None
    if project.inference_profile_id is not None:
        try:
            engine = (
                await get_profile(lab, owner_id, project.inference_profile_id)
            ).engine
        except NotFoundError:
            engine = None
    store = DownloadStore(data_dir)
    download_id = project.model_download_id
    if not await downloads.download_exists(core, store, owner_id, download_id):
        return ProjectModel(engine, None)
    record = store.read(download_id)
    path = download_path(data_dir / "models", record) if record else None
    return ProjectModel(engine, path)


def check_model(model: ProjectModel, sessions: Sequence[EngineSession]) -> None:
    """Fail the node unless the running engine loaded the project's model."""
    if model.path is None:
        raise NodeFailure(CODE, "The project's model is no longer downloaded.")
    if not sessions:
        return  # the engine check of the node reports it
    session = sessions[-1]
    if model.engine is not None and not session_matches_profile_engine(
        session, model.engine
    ):
        raise NodeFailure(CODE, "The running engine is not the profile's engine.")
    if Path(session.model_path).resolve() != model.path.resolve():
        raise NodeFailure(CODE, "The running engine did not load the project's model.")
