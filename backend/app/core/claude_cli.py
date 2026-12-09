"""Run the user's own `claude` CLI (subscription login) as a locked-down subprocess.

`CLAUDE_CODE_ENABLED` is for single-owner local use only: every user of the app
shares the one CLI login and its 2 slots.
"""

import asyncio
import logging
import os
import shutil
import threading
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

TIMEOUT_S = 120
MAX_PROCESSES = 2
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


class ClaudeCliError(Exception):
    """The CLI failed or timed out; never carries its stderr."""


def is_available() -> bool:
    return shutil.which("claude") is not None


def _command() -> list[str]:
    path = shutil.which("claude")
    if path is None:
        raise ClaudeCliError("claude CLI not found")
    return [path]


async def run(
    args: Sequence[str],
    stdin: str,
    cwd: Path,
    command: Sequence[str] | None = None,
) -> AsyncIterator[str]:
    """Stdout lines of one CLI call; the process dies on timeout, cancel or close."""
    argv = [*(command or _command()), *args]
    env = {k: os.environ[k] for k in ENV_KEYS if k in os.environ}
    waited = 0.0
    while not _slots.acquire(blocking=False):
        if waited >= SLOT_WAIT_S:
            raise ClaudeCliError("claude CLI is busy")
        await asyncio.sleep(0.05)
        waited += 0.05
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
        async with asyncio.timeout(TIMEOUT_S):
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
        _slots.release()
