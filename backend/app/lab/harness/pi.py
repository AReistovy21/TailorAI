"""Adapter for pi (`pi --mode json`, one-shot) run as a subprocess.

Pinned to one release (the H1 spike): a different `--version` is refused,
never tried. pi gets only the `bash` tool, whose commands the sandbox
extension sends to the D3 container through the runner shim, and no
project resources (skills, context files, extensions, MCP, sessions).
"""

import json
import logging
import os
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from app.core.settings import BACKEND_DIR
from app.lab.harness.pi_events import PiEventTranslator
from app.lab.harness.process import (
    Clock,
    HarnessProcess,
    parse_command,
    start_process,
)
from app.lab.sandbox.service import run_bounded_subprocess

PINNED_PI_VERSION: str = "1.8.0"
VERSION_TIMEOUT_S: float = 10.0
VERSION_CACHE_S: float = 30.0
VERSION_MAX_CHARS: int = 100
PROVIDER: str = "local"
# Not a key: the local engine checks none, but pi wants a credential per provider.
DUMMY_API_KEY: str = "dummy-not-a-key"
CONTEXT_WINDOW: int = 32768
MAX_TOKENS: int = 4096
# Written by H3; the extension routes every bash command through the shim.
EXTENSION_PATH: Path = Path(__file__).parent / "pi_extension" / "tailor-sandbox.ts"
# `-I` ignores PYTHONPATH and the user site, so the backend dir is added here.
SHIM_CODE: str = (
    f"import sys; sys.path.insert(0, {str(BACKEND_DIR)!r}); "
    "from app.lab.harness.runner_shim import _cli; sys.exit(_cli())"
)

logger = logging.getLogger(__name__)


def shim_argv(data_dir: Path, workdir: Path, image: str) -> list[str]:
    """The command the sandbox extension prefixes to every bash command of a run."""
    return [sys.executable, "-I", "-c", SHIM_CODE, str(data_dir), str(workdir), image]


def build_argv(extension: Path, model: str, task: str) -> list[str]:
    """Arguments after the pi launcher; the task is one argument after `--`."""
    if task.startswith(
        "@"
    ):  # pi reads an `@path` argument as a host file, even after `--`
        raise ValueError("the task must not start with @")
    return [
        "--mode",
        "json",
        "--no-session",
        "--offline",
        "--tools",
        "bash",
        "--no-extensions",
        "-e",
        str(extension),
        "--no-skills",
        "--no-prompt-templates",
        "--no-themes",
        "--no-context-files",
        "--no-mcp",
        "--no-approve",
        "--provider",
        PROVIDER,
        "--model",
        model,
        "--",
        task,
    ]


def build_env(
    agent_dir: Path,
    home: Path,
    sandbox_argv: Sequence[str],
    host_env: Mapping[str, str],
) -> dict[str, str]:
    """The whole environment of pi: an allow-list, none of the server's secrets."""
    env = {
        "PATH": host_env.get("PATH", ""),
        "HOME": str(home),
        "USERPROFILE": str(home),
        "PI_CODING_AGENT_DIR": str(agent_dir),
        "PI_OFFLINE": "1",
        "TAILOR_SANDBOX_ARGV": json.dumps(list(sandbox_argv)),
    }
    if sys.platform == "win32" and "SYSTEMROOT" in host_env:
        env["SYSTEMROOT"] = host_env["SYSTEMROOT"]  # Python and Node need it to start
    return env


def build_models_json(
    base_url: str, model: str, api_key: str | None = None
) -> dict[str, object]:
    """pi's `models.json`: one OpenAI-compatible provider, the engine's model."""
    return {
        "providers": {
            PROVIDER: {
                "baseUrl": base_url,
                "api": "openai-completions",
                "apiKey": api_key or DUMMY_API_KEY,
                "models": [
                    {
                        "id": model,
                        "contextWindow": CONTEXT_WINDOW,
                        "maxTokens": MAX_TOKENS,
                    }
                ],
            }
        }
    }


def write_models_json(path: Path, models: dict[str, object]) -> None:
    """A new file only the server user can read: it can hold a remote engine's key."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(models, f)


# Agent folders of runs (harness runs, Studio agent nodes) under the data dir.
_AGENT_GLOBS = ("harness/*/agent", "harness-projects/*/runs/*/*/agent")


def remove_leftover_agent_dirs(data_dir: Path) -> None:
    """At start no run is live: delete agent folders (models.json, keys) of a crash."""
    for pattern in _AGENT_GLOBS:
        for folder in data_dir.glob(pattern):
            if folder.is_dir() and not folder.is_symlink():
                shutil.rmtree(folder, ignore_errors=True)


class PiRunner:
    """`HarnessRunner` that runs the pi launcher given by `PI_COMMAND`."""

    def __init__(self, command: str | None, clock: Clock = time.monotonic) -> None:
        self._argv: list[str] | None = None
        if command and command.strip():
            try:
                self._argv = parse_command(command)
            except ValueError as error:  # reported as harness_not_installed
                logger.warning("PI_COMMAND refused: %s", error)
        self._clock = clock
        self._cache: tuple[float, str | None] | None = None

    def version(self) -> str | None:
        """`pi --version`, cached for `VERSION_CACHE_S`."""
        now = self._clock()
        if self._cache is not None and 0 <= now - self._cache[0] < VERSION_CACHE_S:
            return self._cache[1]
        version = self._probe_version()
        self._cache = (now, version)
        return version

    def _probe_version(self) -> str | None:
        if self._argv is None:
            return None
        try:
            out = run_bounded_subprocess(
                [*self._argv, "--version"], VERSION_TIMEOUT_S, 4096
            )
        except OSError:
            return None
        lines = out.stdout.strip().splitlines()
        if out.exit_code != 0 or out.timed_out or not lines:
            return None
        return lines[0].strip()[:VERSION_MAX_CHARS]

    def start(
        self, args: Sequence[str], env: Mapping[str, str], cwd: Path
    ) -> HarnessProcess:
        """Spawn pi; its stdout comes out as contract event lines."""
        if self._argv is None:
            raise FileNotFoundError("PI_COMMAND is not set")
        return start_process(
            [*self._argv, *args], env, cwd, PiEventTranslator().translate
        )
