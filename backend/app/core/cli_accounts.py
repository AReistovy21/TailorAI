"""Each user's own Claude Code / agy login (N34), kept in a per-user HOME.

The CLIs keep their login under $HOME, so `<data>/cli-home/<userId>/<provider>/`
(0700) gives every user a separate login. The login runs as a child process whose
sign-in URL is shown to the user; the code the user pastes goes to its stdin.
Never log the URL, the code or any CLI output.

shortcut: the login registry and the rate limit live in this process (one worker,
threads); keep them in Redis if the app ever runs with several workers.
"""

import asyncio
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from app.core.errors import (
    ConflictError,
    NotFoundError,
    TooManyRequestsError,
    UnprocessableError,
)

CliProvider = Literal["claude_code", "agy_gemini"]
CLI_PROVIDERS: tuple[CliProvider, ...] = ("claude_code", "agy_gemini")

BINARY: dict[str, str] = {"claude_code": "claude", "agy_gemini": "agy"}
LOGIN_ARGS: dict[str, list[str]] = {
    "claude_code": ["auth", "login"],
    "agy_gemini": ["login", "--no-browser"],
}
STATUS_ARGS: dict[str, list[str]] = {
    "claude_code": ["auth", "status"],
    "agy_gemini": ["login", "--status"],
}
LOGIN_HOST: dict[str, str] = {
    "claude_code": "claude.ai",
    "agy_gemini": "accounts.google.com",
}

URL_WAIT_S = 20.0
CODE_WAIT_S = 30.0
LOGIN_TTL_S = 300.0
STATUS_TTL_S = 60.0
STATUS_TIMEOUT_S = 15.0
MAX_STARTS = 5
START_WINDOW_S = 600.0
MAX_URL_LEN = 4096
_URL = re.compile(r"https://\S+")
_CODE = re.compile(r"[\x21-\x7e]{1,2048}")

type Resolver = Callable[[str], list[str] | None]


def which_binary(provider: str) -> list[str] | None:
    path = shutil.which(BINARY[provider])
    return [path] if path else None


def request_home(provider: str) -> Path | None:
    """The current user's home for `provider` in per-user mode; None in shared mode."""
    from flask import current_app, has_app_context

    from app.core.auth.guard import current_user

    if not has_app_context():
        return None
    accounts: CliAccounts | None = current_app.extensions.get("cli_accounts")
    if accounts is None:
        return None
    return accounts.home(current_user().user_id, provider)


def check_code(code: str) -> str:
    """The pasted code: 1-2048 visible ASCII characters, so no newline can slip in."""
    if not _CODE.fullmatch(code):
        raise UnprocessableError("invalid_code", "The code is not valid")
    return code


@dataclass
class _Login:
    user_id: uuid.UUID
    provider: str
    proc: subprocess.Popen[str]
    cwd: str
    timer: threading.Timer | None = field(default=None, repr=False)


def _end(login: _Login) -> None:
    """Kill the process and drop its temp folder; safe to call twice."""
    if login.timer:
        login.timer.cancel()
    if login.proc.poll() is None:
        login.proc.kill()
    login.proc.wait()
    for pipe in (login.proc.stdin, login.proc.stdout):
        if pipe:
            pipe.close()
    shutil.rmtree(login.cwd, ignore_errors=True)


class CliAccounts:
    def __init__(
        self,
        data_dir: Path,
        resolve: Resolver = which_binary,
        *,
        login_ttl: float = LOGIN_TTL_S,
        code_wait: float = CODE_WAIT_S,
    ) -> None:
        self._base = data_dir / "cli-home"
        self._resolve = resolve
        self._ttl, self._code_wait = login_ttl, code_wait
        self._lock = threading.Lock()
        self._logins: dict[str, _Login] = {}
        self._starts: dict[uuid.UUID, deque[float]] = {}
        self._status: dict[tuple[uuid.UUID, str], tuple[float, bool]] = {}

    def installed(self, provider: str) -> bool:
        return self._resolve(provider) is not None

    def home(self, user_id: uuid.UUID, provider: str) -> Path:
        """The user's home for a provider, built only from a uuid and the allow-list."""
        if not isinstance(user_id, uuid.UUID):
            raise TypeError("user_id must be a UUID")
        if provider not in CLI_PROVIDERS:
            raise NotFoundError("cli_provider_not_found", "Unknown provider")
        return self._base / str(user_id) / provider

    def _make_home(self, user_id: uuid.UUID, provider: str) -> Path:
        home = self.home(user_id, provider)
        self._base.parent.mkdir(parents=True, exist_ok=True)
        for folder in (self._base, self._base / str(user_id), home):
            folder.mkdir(exist_ok=True, mode=0o700)
            folder.chmod(0o700)
        return home

    def forget(self, user_id: uuid.UUID, provider: str) -> None:
        self._status.pop((user_id, provider), None)

    def _env(self, home: Path) -> dict[str, str]:
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        env["HOME"] = str(home)
        return env

    def _run_status(self, user_id: uuid.UUID, provider: str) -> bool:
        home = self.home(user_id, provider)
        binary = self._resolve(provider)
        if binary is None or not home.is_dir():
            return False
        try:
            with tempfile.TemporaryDirectory() as cwd:
                done = subprocess.run(
                    [*binary, *STATUS_ARGS[provider]],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    cwd=cwd,
                    env=self._env(home),
                    timeout=STATUS_TIMEOUT_S,
                    text=True,
                )
            if provider == "agy_gemini":
                return done.returncode == 0
            return json.loads(done.stdout).get("loggedIn") is True
        except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError):
            return False

    async def connected(self, user_id: uuid.UUID, provider: str) -> bool:
        """Logged in for this user; the answer is kept for STATUS_TTL_S seconds."""
        key = (user_id, provider)
        hit = self._status.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        ok = await asyncio.to_thread(self._run_status, user_id, provider)
        self._status[key] = (time.monotonic() + STATUS_TTL_S, ok)
        return ok

    def _check_rate(self, user_id: uuid.UUID) -> None:
        now = time.monotonic()
        recent = self._starts.setdefault(user_id, deque())
        while recent and recent[0] <= now - START_WINDOW_S:
            recent.popleft()
        if len(recent) >= MAX_STARTS:
            raise TooManyRequestsError(
                "too_many_logins",
                "Too many login attempts, try again later",
                int(recent[0] + START_WINDOW_S - now) + 1,
            )
        recent.append(now)

    def _pop_for(self, user_id: uuid.UUID, provider: str) -> list[_Login]:
        with self._lock:
            ids = [
                i
                for i, x in self._logins.items()
                if x.user_id == user_id and x.provider == provider
            ]
            return [self._logins.pop(i) for i in ids]

    def _expire(self, login_id: str) -> None:
        with self._lock:
            login = self._logins.pop(login_id, None)
        if login:
            _end(login)

    def _start(self, user_id: uuid.UUID, provider: str) -> tuple[str, str]:
        binary = self._resolve(provider)
        if binary is None:
            raise ConflictError("cli_not_installed", "This CLI is not installed")
        self._check_rate(user_id)
        for old in self._pop_for(user_id, provider):
            _end(old)
        home = self._make_home(user_id, provider)
        env = self._env(home)
        env["BROWSER"] = "true"  # harmless: nothing may open on the server
        cwd = tempfile.mkdtemp()
        try:
            proc = subprocess.Popen(
                [*binary, *LOGIN_ARGS[provider]],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=cwd,
                env=env,
                text=True,
            )
        except OSError:
            shutil.rmtree(cwd, ignore_errors=True)
            raise UnprocessableError("login_failed", "The login failed") from None
        login = _Login(user_id, provider, proc, cwd)
        url = self._read_url(login)
        if url is None:
            _end(login)
            raise UnprocessableError("login_failed", "The login failed")
        login_id = uuid.uuid4().hex
        login.timer = threading.Timer(self._ttl, self._expire, [login_id])
        login.timer.daemon = True
        with self._lock:
            self._logins[login_id] = login
        login.timer.start()
        return login_id, url

    def _read_url(self, login: _Login) -> str | None:
        """The first https URL the CLI prints, if its host is the expected one."""
        lines: queue.Queue[str | None] = queue.Queue()
        stdout = login.proc.stdout
        assert stdout is not None

        def pump() -> None:  # keeps draining so the CLI never blocks on a full pipe
            try:
                for line in stdout:
                    lines.put(line)
            except (OSError, ValueError):
                pass  # the pipe was closed by _end
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
        deadline = time.monotonic() + URL_WAIT_S
        while (left := deadline - time.monotonic()) > 0:
            try:
                line = lines.get(timeout=left)
            except queue.Empty:
                return None
            if line is None:
                return None
            found = _URL.search(line)
            if found:
                url = found.group(0)
                parsed = urlparse(url)
                ok = (
                    len(url) <= MAX_URL_LEN
                    and parsed.hostname == LOGIN_HOST[login.provider]
                )
                return url if ok else None
        return None

    async def start_login(self, user_id: uuid.UUID, provider: str) -> tuple[str, str]:
        """Spawn the login; returns (login id, sign-in URL)."""
        self.home(user_id, provider)  # validates uuid and provider
        return await asyncio.to_thread(self._start, user_id, provider)

    def _take(self, user_id: uuid.UUID, provider: str, login_id: str) -> _Login:
        with self._lock:
            login = self._logins.get(login_id)
            if not login or login.user_id != user_id or login.provider != provider:
                raise NotFoundError("cli_login_not_found", "Login not found")
            return self._logins.pop(login_id)

    def _send(self, login: _Login, code: str) -> None:
        try:
            assert login.proc.stdin is not None
            login.proc.stdin.write(code + "\n")
            login.proc.stdin.flush()
            login.proc.stdin.close()
            login.proc.wait(self._code_wait)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass  # the status check below decides
        finally:
            _end(login)

    async def finish_login(
        self, user_id: uuid.UUID, provider: str, login_id: str, code: str
    ) -> bool:
        check_code(code)
        login = self._take(user_id, provider, login_id)
        await asyncio.to_thread(self._send, login, code)
        self.forget(user_id, provider)
        if not await self.connected(user_id, provider):
            raise UnprocessableError("login_failed", "The login failed")
        return True

    def _disconnect(self, user_id: uuid.UUID, provider: str) -> None:
        for login in self._pop_for(user_id, provider):
            _end(login)
        home = self.home(user_id, provider)
        binary = self._resolve(provider)
        if provider == "claude_code" and binary and home.is_dir():
            try:
                with tempfile.TemporaryDirectory() as cwd:
                    subprocess.run(
                        [*binary, "auth", "logout"],
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        cwd=cwd,
                        env=self._env(home),
                        timeout=STATUS_TIMEOUT_S,
                    )
            except (OSError, subprocess.TimeoutExpired):
                pass  # deleting the home below removes the login anyway
        shutil.rmtree(home, ignore_errors=True)

    async def disconnect(self, user_id: uuid.UUID, provider: str) -> None:
        """Log out when possible and delete the user's home for this provider."""
        await asyncio.to_thread(self._disconnect, user_id, provider)
        self.forget(user_id, provider)

    async def list_accounts(self, user_id: uuid.UUID) -> list[tuple[str, bool, bool]]:
        return [
            (p, self.installed(p), await self.connected(user_id, p))
            for p in CLI_PROVIDERS
        ]
