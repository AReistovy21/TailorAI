"""Debounce: sync a user's files 20 s after the last change of any of them."""

import asyncio
import logging
import threading
import uuid
from collections.abc import Callable, Collection
from pathlib import Path

from flask import current_app
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.knowledge import service
from app.knowledge.store import KnowledgeStore

log = logging.getLogger(__name__)
DELAY = 20.0

# shortcut: timers live in this process only (one gunicorn worker); use a queue
# if the app runs with several workers.
_timers: dict[uuid.UUID, threading.Timer] = {}
_pending: dict[uuid.UUID, set[str]] = {}
_lock = threading.Lock()
_run_locks: dict[uuid.UUID, threading.Lock] = {}
_tries: dict[uuid.UUID, int] = {}
MAX_TRIES = 10  # about 3 minutes of retries while a job keeps running


def request_sync(user_id: uuid.UUID) -> None:
    """Schedule a reconcile of the user; no-op when the Knowledge Base is off."""
    store = current_app.extensions["knowledge_store"]
    if store is None:
        return
    maker = current_app.extensions["core_sessionmaker"]
    data_dir = current_app.extensions["data_dir"]
    _arm(user_id, lambda: _run(user_id, maker, data_dir, store))


def _arm(user_id: uuid.UUID, job: Callable[[], None]) -> None:
    timer = threading.Timer(DELAY, job)
    timer.daemon = True
    with _lock:
        old = _timers.pop(user_id, None)
        if old:
            old.cancel()
        _timers[user_id] = timer
    timer.start()


def _run(
    user_id: uuid.UUID,
    maker: async_sessionmaker[AsyncSession],
    data_dir: Path,
    store: KnowledgeStore,
) -> None:
    with _lock:
        _timers.pop(user_id, None)
        run_lock = _run_locks.setdefault(user_id, threading.Lock())
    with run_lock:  # two runs of one user never overlap
        _run_locked(user_id, maker, data_dir, store)


def _run_locked(
    user_id: uuid.UUID,
    maker: async_sessionmaker[AsyncSession],
    data_dir: Path,
    store: KnowledgeStore,
) -> None:
    with _lock:
        pending: Collection[str] = _pending.pop(user_id, set())

    async def go() -> set[str]:
        async with maker() as session:
            return await service.reconcile(
                session,
                user_id,
                data_dir,
                store,
                pending=pending,
            )

    try:
        busy = asyncio.run(go())
    except Exception as error:  # noqa: BLE001 - never breaks a request; no text or paths
        log.warning("knowledge sync failed: %s", type(error).__name__)
        busy = set(pending)
    with _lock:
        tries = _tries.get(user_id, 0) + 1 if busy else 0
        _tries[user_id] = tries
        retry = bool(busy) and tries < MAX_TRIES
        if retry:
            _pending[user_id] = busy
    if retry:  # an ingestion job was running: try again later
        _arm(user_id, lambda: _run(user_id, maker, data_dir, store))
