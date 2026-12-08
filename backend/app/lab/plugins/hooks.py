"""Hooks from `control/hooks.json`: commands, prompt text and plugin tools on events.

A failing or timed-out hook blocks `before_tool_call` (fail closed) and is logged
and ignored on every other event. Exit code 2 of a command hook blocks on any event.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal, Protocol, get_args

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator

from app.lab.plugins.protocols import ToolResult

type HookEvent = Literal[
    "project.open",
    "run.before_start",
    "before_tool_call",
    "after_tool_result",
    "before_settle",
    "node.completed",
    "run.finished",
]
EVENTS: frozenset[str] = frozenset(get_args(HookEvent.__value__))
FAIL_CLOSED_EVENTS: frozenset[str] = frozenset({"before_tool_call"})
MAX_HOOKS: int = 50
MAX_INJECT_BYTES: int = 8192
MAX_TOTAL_INJECT_BYTES: int = 65_536
MAX_HOOKS_FILE_BYTES: int = 65_536
MAX_HOOK_ARGS_BYTES: int = 4096
DEFAULT_TIMEOUT_S: float = 10.0
MAX_TIMEOUT_S: float = 60.0
BLOCK_EXIT_CODE: int = 2

logger = logging.getLogger(__name__)


class _Hook(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event: HookEvent


class CommandHook(_Hook):
    """Run an argv (in the D3 container in production) with the event JSON on stdin."""

    type: Literal["command"]
    command: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    timeout: float = Field(default=DEFAULT_TIMEOUT_S, gt=0, le=MAX_TIMEOUT_S)


class PromptHook(_Hook):
    """Inject fixed text into what the agent sees."""

    type: Literal["prompt"]
    text: str

    @field_validator("text")
    @classmethod
    def _at_most_8_kib(cls, text: str) -> str:
        if len(text.encode()) > MAX_INJECT_BYTES:
            raise ValueError("prompt hook text is over 8 KiB")
        return text


class PluginHook(_Hook):
    """Call a plugin tool with the event payload merged with static arguments."""

    type: Literal["plugin"]
    plugin: str = Field(min_length=1, max_length=100)
    tool: str = Field(min_length=1, max_length=100)
    arguments: dict[str, JsonValue] | None = None

    @field_validator("arguments")
    @classmethod
    def _arguments_at_most_4_kib(
        cls, arguments: dict[str, JsonValue] | None
    ) -> dict[str, JsonValue] | None:
        if arguments is None:
            return None
        try:
            encoded = json.dumps(arguments, allow_nan=False).encode()
        except ValueError as exc:
            raise ValueError("plugin hook arguments must be valid JSON") from exc
        if len(encoded) > MAX_HOOK_ARGS_BYTES:
            raise ValueError("plugin hook arguments are over 4 KiB")
        return arguments


type Hook = Annotated[
    CommandHook | PromptHook | PluginHook, Field(discriminator="type")
]


class _HooksFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hooks: list[Hook] = Field(default_factory=list, max_length=MAX_HOOKS)


def parse_hooks(raw: str | bytes) -> list[Hook]:
    """Validate a hooks document; pydantic `ValidationError` when it is invalid."""
    return _HooksFile.model_validate_json(raw).hooks


def load_hooks(control_dir: Path) -> list[Hook]:
    """Hooks of `control_dir/hooks.json`; none when the file is absent.

    Plugin-hook results are untrusted text: callers pass them through `redact`
    (done by the runner layer, P12.3c).
    """
    if control_dir.is_symlink() or control_dir.is_junction():
        raise ValueError("the control folder must not be a symlink")
    path = control_dir / "hooks.json"
    if path.is_symlink():
        raise ValueError("hooks.json must not be a symlink")
    if not path.is_file():
        return []
    if path.stat().st_size > MAX_HOOKS_FILE_BYTES:
        raise ValueError("hooks.json is over 64 KiB")
    return parse_hooks(path.read_bytes())


@dataclass(frozen=True)
class CommandResult:
    """How a command hook ended."""

    exit_code: int
    stdout: str
    timed_out: bool


class CommandRunner(Protocol):
    """Runs a command hook (the D3 container in production)."""

    def run(self, argv: Sequence[str], stdin: bytes, timeout_s: float) -> CommandResult:
        """Run `argv` with `stdin`, killed after `timeout_s`; OSError if not started."""
        ...


class HookTools(Protocol):
    """The part of the plugin registry a plugin hook needs."""

    def call_tool(
        self, plugin_id: str, name: str, args: Mapping[str, object]
    ) -> ToolResult:
        """Call a plugin tool; never raises."""
        ...


@dataclass(frozen=True)
class HookInjection:
    """Metadata of one injected text (never carries the text itself)."""

    plugin: str | None
    tool: str | None
    bytes: int


@dataclass(frozen=True)
class HookDecision:
    """Whether the event's action is blocked, why, and text to inject."""

    block: bool
    reason: str | None
    inject: list[str] = field(default_factory=list)
    injections: list[HookInjection] = field(default_factory=list)


def _cut(text: str) -> str:
    return text.encode()[:MAX_INJECT_BYTES].decode(errors="ignore")


def _capped(
    entries: list[tuple[str, HookInjection]],
) -> tuple[list[str], list[HookInjection]]:
    """Drop what goes over `MAX_TOTAL_INJECT_BYTES` in total."""
    kept_text: list[str] = []
    kept_meta: list[HookInjection] = []
    total = 0
    for text, meta in entries:
        total += len(text.encode())
        if total > MAX_TOTAL_INJECT_BYTES:
            break
        kept_text.append(text)
        kept_meta.append(meta)
    return kept_text, kept_meta


class HookDispatcher:
    """Runs the hooks of an event in file order."""

    def __init__(
        self, hooks: Sequence[Hook], runner: CommandRunner, tools: HookTools
    ) -> None:
        self._hooks = list(hooks)
        self._runner = runner
        self._tools = tools

    def run(self, event: str, payload: Mapping[str, object]) -> HookDecision:
        """Dispatch `event`; stops at the first hook that blocks."""
        if event not in EVENTS:
            raise ValueError(f"unknown hook event {event}")
        entries: list[tuple[str, HookInjection]] = []
        for index, hook in enumerate(self._hooks):
            if hook.event != event:
                continue
            if isinstance(hook, PromptHook):
                meta = HookInjection(None, None, len(hook.text.encode()))
                entries.append((hook.text, meta))
                continue
            if isinstance(hook, PluginHook):
                args = {**payload, **(hook.arguments or {})}
                result = self._tools.call_tool(hook.plugin, hook.tool, args)
                if result.ok:
                    text = _cut(result.content)
                    meta = HookInjection(hook.plugin, hook.tool, len(text.encode()))
                    entries.append((text, meta))
                    continue
                failure = f"plugin hook failed: {result.error}"
            else:
                outcome = self._run_command(hook, event, payload)
                if isinstance(outcome, HookDecision):
                    kept_text, kept_meta = _capped(entries)
                    return HookDecision(True, outcome.reason, kept_text, kept_meta)
                if outcome is None:
                    continue
                failure = outcome
            if event in FAIL_CLOSED_EVENTS:
                kept_text, kept_meta = _capped(entries)
                return HookDecision(
                    True, f"hook {index} {failure}", kept_text, kept_meta
                )
            logger.warning("hook %d on %s ignored: %s", index, event, failure)
        kept_text, kept_meta = _capped(entries)
        return HookDecision(False, None, kept_text, kept_meta)

    def _run_command(
        self, hook: CommandHook, event: str, payload: Mapping[str, object]
    ) -> HookDecision | str | None:
        """A blocking decision, a failure text, or None when the hook passed."""
        stdin = json.dumps({"event": event, "payload": dict(payload)}).encode()
        try:
            result = self._runner.run(hook.command, stdin, hook.timeout)
        except OSError as exc:
            return f"could not start: {type(exc).__name__}"
        if result.timed_out:
            return f"timed out after {hook.timeout:g} s"
        if result.exit_code == BLOCK_EXIT_CODE:
            return HookDecision(
                True, _cut(result.stdout.strip()) or "blocked by a hook"
            )
        if result.exit_code != 0:
            return f"exited with code {result.exit_code}"
        return None
