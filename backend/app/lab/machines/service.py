"""Machines use case: this machine, plus the remote ones of the user (P11.1)."""

import hashlib
import hmac
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.lab.hardware import service as hardware_service
from app.lab.hardware.domain import Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines.models import RemoteMachine
from app.lab.machines.target import LOCAL_MACHINE_ID

OFFLINE_AFTER = timedelta(seconds=60)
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
