"""Machines use case: this machine, plus the remote ones of the user (P11.1)."""

import hashlib
import hmac
import secrets
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.jobs import remote as remote_jobs
from app.core.schemas import parse
from app.lab.hardware import service as hardware_service
from app.lab.hardware.domain import Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines.job_params import ModelDownloadParams
from app.lab.machines.models import RemoteDownload, RemoteMachine
from app.lab.machines.target import (
    COLAB_MACHINE_ID,
    LOCAL_MACHINE_ID,
    TARGET_JOB_TYPES,
    JobType,
    MachineTarget,
)

OFFLINE_AFTER = timedelta(seconds=60)
# Remote job kinds a user may start, with the model their params must fit (P11.3).
REMOTE_JOB_PARAMS: dict[str, type[BaseModel]] = {"model_download": ModelDownloadParams}
_NOT_FOUND = ("machine_not_found", "Machine not found.")
MachineStatus = Literal["pending", "online", "busy", "offline"]


@dataclass(frozen=True)
class Machine:
    id: UUID
    name: str
    is_local: bool
    status: str
    hardware: Hardware


def list_machines(
    probe: HardwareProbe, store: ProfileStore, table: Mapping[str, float]
) -> list[Machine]:
    hardware = hardware_service.get_hardware(probe, store, table)
    return [Machine(LOCAL_MACHINE_ID, "This machine", True, "online", hardware)]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: str, token_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), token_hash)


def machine_status(
    machine: RemoteMachine, now: datetime | None = None, is_busy: bool = False
) -> MachineStatus:
    """Derived from the agent's last call and whether it runs a job (P11.2)."""
    if machine.last_seen_at is None:
        return "pending"
    if (now or datetime.now(UTC)) - machine.last_seen_at > OFFLINE_AFTER:
        return "offline"
    return "busy" if is_busy else "online"


async def get_by_token(session: AsyncSession, token: str) -> RemoteMachine | None:
    """The machine of an agent token. The hash of a 256-bit random token cannot be
    steered, so an equality lookup leaks nothing a timing attack could use."""
    return await session.scalar(
        select(RemoteMachine).where(RemoteMachine.token_hash == hash_token(token))
    )


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "machine_name_taken", "You already have a machine with this name."
        ) from error


async def create(
    session: AsyncSession, owner_id: UUID, name: str
) -> tuple[RemoteMachine, str]:
    token = secrets.token_urlsafe(32)
    machine = RemoteMachine(owner_id=owner_id, name=name, token_hash=hash_token(token))
    session.add(machine)
    await _commit(session)
    await session.refresh(machine)
    return machine, token


async def list_for_owner(session: AsyncSession, owner_id: UUID) -> list[RemoteMachine]:
    rows = await session.scalars(
        select(RemoteMachine)
        .where(RemoteMachine.owner_id == owner_id)
        .order_by(RemoteMachine.created_at, RemoteMachine.id)
    )
    return list(rows)


async def _get(
    session: AsyncSession, owner_id: UUID, machine_id: UUID
) -> RemoteMachine:
    if machine_id == LOCAL_MACHINE_ID:
        raise ConflictError("machine_is_local", "This machine cannot be changed.")
    machine = await session.scalar(
        select(RemoteMachine).where(
            RemoteMachine.id == machine_id, RemoteMachine.owner_id == owner_id
        )
    )
    if machine is None:
        raise NotFoundError("machine_not_found", "Machine not found.")
    return machine


async def rename(
    session: AsyncSession, owner_id: UUID, machine_id: UUID, name: str
) -> RemoteMachine:
    machine = await _get(session, owner_id, machine_id)
    machine.name = name
    await _commit(session)
    await session.refresh(machine)
    return machine


async def remove(session: AsyncSession, owner_id: UUID, machine_id: UUID) -> None:
    await session.delete(await _get(session, owner_id, machine_id))
    await session.commit()


async def rotate_token(
    session: AsyncSession, owner_id: UUID, machine_id: UUID
) -> tuple[RemoteMachine, str]:
    machine = await _get(session, owner_id, machine_id)
    token = secrets.token_urlsafe(32)
    machine.token_hash = hash_token(token)
    await session.commit()
    await session.refresh(machine)
    return machine, token


async def _owned(
    session: AsyncSession, owner_id: UUID, machine_id: UUID
) -> RemoteMachine:
    """The caller's remote machine; the local id and any other id are 404."""
    machine = await session.scalar(
        select(RemoteMachine).where(
            RemoteMachine.id == machine_id, RemoteMachine.owner_id == owner_id
        )
    )
    if machine is None:
        raise NotFoundError(*_NOT_FOUND)
    return machine


async def resolve_machine_target(
    session: AsyncSession, owner_id: UUID, machine_id: UUID | None
) -> MachineTarget:
    """Local for None or the local id; the caller's remote machine if it is online."""
    if machine_id is None or machine_id == LOCAL_MACHINE_ID:
        return MachineTarget(id=LOCAL_MACHINE_ID, is_local=True)
    machine = await _owned(session, owner_id, machine_id)
    if machine_status(machine) in ("pending", "offline"):
        raise ConflictError("machine_offline", "The machine is not connected.")
    return MachineTarget(id=machine.id, is_local=False, kind="agent")


async def resolve_job_target(
    lab: async_sessionmaker[AsyncSession] | None,
    owner_id: UUID,
    machine_id: UUID | None,
    job_type: JobType,
    colab_connected: Callable[[], Awaitable[bool]] | None = None,
) -> MachineTarget:
    """The target a job-starting route runs on: 404 unknown or not the caller's,
    409 offline or Colab not connected, 422 when that kind of target cannot run
    `job_type`."""
    if machine_id is None or machine_id == LOCAL_MACHINE_ID:
        return MachineTarget(id=LOCAL_MACHINE_ID, is_local=True)
    if machine_id == COLAB_MACHINE_ID:
        if job_type not in TARGET_JOB_TYPES["colab"]:
            raise UnprocessableError(
                "job_type_not_supported_on_machine",
                "This machine cannot run this kind of job.",
            )
        if colab_connected is None or not await colab_connected():
            raise ConflictError(
                "colab_not_connected", "Google Colab is not connected for this account."
            )
        target = MachineTarget(id=COLAB_MACHINE_ID, is_local=False, kind="colab")
    elif lab is None:  # no Lab database: no remote machines either
        raise NotFoundError(*_NOT_FOUND)
    else:
        async with lab() as session:
            target = await resolve_machine_target(session, owner_id, machine_id)
    if job_type not in TARGET_JOB_TYPES[target.kind]:
        raise UnprocessableError(
            "job_type_not_supported_on_machine",
            "This machine cannot run this kind of job.",
        )
    return target


async def start_remote_job(
    lab: AsyncSession,
    core: AsyncSession,
    owner_id: UUID,
    machine_id: UUID,
    kind: str,
    params: dict[str, object],
) -> UUID:
    """Queue a job on the caller's online remote machine; returns the Core job id."""
    model = REMOTE_JOB_PARAMS.get(kind)
    if model is None:
        raise UnprocessableError("unknown_job_kind", "Unknown job kind.")
    checked = parse(model, params, "params")
    target = await resolve_machine_target(lab, owner_id, machine_id)
    if target.is_local:  # local jobs use the existing job routes
        raise NotFoundError(*_NOT_FOUND)
    return await remote_jobs.create_remote_job(
        core, owner_id, target.id, kind, checked.model_dump(by_alias=True)
    )


async def add_download(session: AsyncSession, download: RemoteDownload) -> None:
    """Stage a download record; the caller commits once its job is closed."""
    session.add(download)
    await session.flush()


async def list_downloads(
    session: AsyncSession, owner_id: UUID, machine_id: UUID, limit: int, offset: int
) -> tuple[list[RemoteDownload], int]:
    """A page of the downloads of the caller's machine, newest first, and the total."""
    await _owned(session, owner_id, machine_id)
    match = (
        RemoteDownload.owner_id == owner_id,
        RemoteDownload.machine_id == machine_id,
    )
    total = await session.scalar(
        select(func.count()).select_from(RemoteDownload).where(*match)
    )
    rows = await session.scalars(
        select(RemoteDownload)
        .where(*match)
        .order_by(RemoteDownload.created_at.desc(), RemoteDownload.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0
