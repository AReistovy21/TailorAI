"""Run the user's own `claude` CLI (subscription login) as a locked-down subprocess.

Without a `home`, `CLAUDE_CODE_ENABLED` single-owner mode: every user shares the
one CLI login and its 2 slots. With a `home` (`CLI_HOMES=1`, N34) the call runs with
HOME set to that user's own directory, one call at a time per home, 8 in all.
"""

import asyncio
import logging
import os
import shutil
import threading
from collections.abc import AsyncGenerator, Sequence
from pathlib import Path

TIMEOUT_S = 120
MAX_PROCESSES = 2
MAX_HOME_PROCESSES = 8
LINE_LIMIT = 16 * 1024 * 1024
OUTPUT_LIMIT = 4 * 1024 * 1024
SLOT_WAIT_S = 60
# Only what the CLI needs to find its login; no secret of the server gets in.
ENV_KEYS = ("PATH", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "SYSTEMROOT")
# Flags of every call: no skills, no user or project settings, no saved session.
BASE_ARGS = (
    "-p",
    "--no-session-persistence",
    "--disable-slash-commands",
    "--setting-sources",
    "",
)

log = logging.getLogger(__name__)
# A thread semaphore: the app runs each request on its own event loop.
_slots = threading.BoundedSemaphore(MAX_PROCESSES)
_global_slots = threading.BoundedSemaphore(MAX_HOME_PROCESSES)
# shortcut: one entry per home, never pruned; prune if users reach thousands
_home_slots: dict[str, threading.BoundedSemaphore] = {}
_home_slots_lock = threading.Lock()


class ClaudeCliError(Exception):
    """The CLI failed or timed out; never carries its stderr."""


def is_available() -> bool:
    return shutil.which("claude") is not None


def _command() -> list[str]:
    path = shutil.which("claude")
    if path is None:
        raise ClaudeCliError("claude CLI not found")
    return [path]


def _home_env(home: Path) -> dict[str, str]:
    """Only PATH (and SYSTEMROOT on Windows) plus the user's own HOME."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
    env["HOME"] = str(home)
    return env


async def _acquire(home: Path | None) -> list[threading.BoundedSemaphore]:
    """The slots of one call, waiting up to SLOT_WAIT_S; they are all held on return."""
    if home is None:
        wanted = [_slots]
    else:
        with _home_slots_lock:
            own = _home_slots.setdefault(str(home), threading.BoundedSemaphore(1))
        wanted = [own, _global_slots]
    held: list[threading.BoundedSemaphore] = []
    waited = 0.0
    try:
        for slot in wanted:
            while not slot.acquire(blocking=False):
                if waited >= SLOT_WAIT_S:
                    raise ClaudeCliError("claude CLI is busy")
                await asyncio.sleep(0.05)
                waited += 0.05
            held.append(slot)
    except BaseException:
        for slot in held:
            slot.release()
        raise
    return held


async def run(
    args: Sequence[str],
    stdin: str,
    cwd: Path,
    command: Sequence[str] | None = None,
    home: Path | None = None,
    timeout_s: float = TIMEOUT_S,
) -> AsyncGenerator[str]:
    """Stdout lines of one CLI call; the process dies on timeout, cancel or close."""
    argv = [*(command or _command()), *args]
    if home is None:
        env = {k: os.environ[k] for k in ENV_KEYS if k in os.environ}
    else:
        env = _home_env(home)
    held = await _acquire(home)
    proc: asyncio.subprocess.Process | None = None
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            cwd=cwd,
            env=env,
            limit=LINE_LIMIT,
        )
        assert proc.stdin and proc.stdout
        proc.stdin.write(stdin.encode())
        await proc.stdin.drain()
        proc.stdin.close()
        async with asyncio.timeout(timeout_s):
            total = 0
            async for raw in proc.stdout:
                total += len(raw)
                if total > OUTPUT_LIMIT:
                    raise ClaudeCliError("claude CLI output too large")
                yield raw.decode(errors="replace")
            code = await proc.wait()
        if code != 0:
            log.warning("claude CLI exited with code %s", code)
            raise ClaudeCliError("claude CLI failed")
    except TimeoutError:
        raise ClaudeCliError("claude CLI timed out") from None
    finally:
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()
        for slot in held:
            slot.release()
