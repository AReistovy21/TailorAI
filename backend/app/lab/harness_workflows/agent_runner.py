"""Node type `agent`: one pi task in the project's sandbox (`work/`, D13).

The composed instructions go to the agent folder of the run (`APPEND_SYSTEM.md`
in pi's agent dir), outside `work/` and `control/`; the container mounts only
`work/`. pi events become `node.log` events, redacted and truncated.
"""

import contextlib
import json
import shutil
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import JsonValue, ValidationError

from app.lab.engines.adapters.openai_compatible.engine import served_model
from app.lab.harness.pi import (
    EXTENSION_PATH,
    build_argv,
    build_env,
    build_models_json,
    shim_argv,
    write_models_json,
)
from app.lab.harness.process import HarnessRunner, drive
from app.lab.harness.service import (
    FALLBACK_MODEL,
    Engine,
    EngineSessions,
    SandboxStatusSource,
    harness_status,
    local_engine,
)
from app.lab.harness_projects import folders
from app.lab.harness_workflows.model_binding import ProjectModel, check_model
from app.lab.harness_workflows.plugin_access import RunPlugins
from app.lab.harness_workflows.templates import TemplateError, render
from app.lab.plugins.control_files import CONTROL_FILES_PLUGIN_ID
from app.lab.plugins.hooks import (
    CommandResult,
    CommandRunner,
    HookDecision,
    HookDispatcher,
    load_hooks,
)
from app.lab.plugins.markdown_files import ControlScan, Scope, scan_control
from app.lab.sandbox.service import validate_workdir
from app.lab.workflows.engine import NodeContext, NodeFailure, NodeResult, NodeWaiting
from app.lab.workflows.schema import Node

MAX_LOG_CHARS = 2000
MAX_FINAL_CHARS = 8192
DEFAULT_MAX_MINUTES = 10
MAX_MINUTES = 60
INSTRUCTIONS_FILE = "APPEND_SYSTEM.md"  # pi appends it to its system prompt
ENGINE_MESSAGE = "No engine is running: start one before running an agent node."


class NoSandboxCommandRunner:
    """Command hooks run only in the D3 container; that runner is not built yet."""

    # shortcut: every command hook fails to start (blocks only `before_tool_call`,
    # which this step does not dispatch); upgrade with a sandboxed CommandRunner.
    def run(self, argv: Sequence[str], stdin: bytes, timeout_s: float) -> CommandResult:
        raise OSError("command hooks need the sandbox runner")


@dataclass(frozen=True)
class HarnessSettings:
    """App-wide pieces an agent node needs: pi, the sandbox, the engine, hooks."""

    harness: HarnessRunner
    sandbox: SandboxStatusSource
    engines: EngineSessions
    image: str
    host_env: Mapping[str, str]
    hook_runner: CommandRunner


@dataclass(frozen=True)
class AgentScope:
    """The run an agent node belongs to."""

    data_dir: Path
    project_id: uuid.UUID
    run_dir: Path  # agent folders of this run go here, outside work/ and control/
    context_size: int | None
    cancelled: Callable[[], bool]
    model: ProjectModel | None = None  # None: the project names no model
    # the user's remote engine, used instead of local; holds the key, so no repr
    remote: Engine | None = field(default=None, repr=False)


@dataclass
class _Collector:
    """Each pi contract line: counted, kept when final, logged redacted."""

    log: Callable[[str], None]
    redact: Callable[[object], object]
    tool_calls: int = 0
    final: str = ""
    reason: str | None = None

    def __call__(self, line: bytes | None) -> None:
        if line is None:
            return
        try:
            event = json.loads(line)
        except ValueError:
            return
        if not isinstance(event, dict):
            return
        if event.get("type") == "tool_call":
            self.tool_calls += 1
        if event.get("type") == "final":
            reason = event.get("reason")
            kind = reason.get("kind") if isinstance(reason, dict) else None
            self.reason = kind if isinstance(kind, str) else None
            text = event.get("text")
            self.final = text if isinstance(text, str) else ""
        # redact the object first: dumps escapes some secrets past recognition,
        # and a cut could split one
        self.log(json.dumps(self.redact(event))[:MAX_LOG_CHARS])


def _files(work: Path) -> dict[str, tuple[int, int]]:
    """Size and mtime of every regular file in `work` (links skipped, bounded)."""
    items, _ = folders.list_files(work)
    stats: dict[str, tuple[int, int]] = {}
    for path, is_dir, _size in items:
        if is_dir:
            continue
        try:
            info = (work / path).stat()
        except OSError:
            continue
        stats[path] = (info.st_size, info.st_mtime_ns)
    return stats


def _changed(
    before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]
) -> list[str]:
    return sorted(
        p for p in before.keys() | after.keys() if before.get(p) != after.get(p)
    )


def _max_minutes(node: Node) -> int:
    value = node.config.get("maxMinutes", DEFAULT_MAX_MINUTES)
    if not isinstance(value, int) or not 1 <= value <= MAX_MINUTES:
        raise NodeFailure("node_config_invalid", "config.maxMinutes must be 1 to 60")
    return value


class AgentRunner:
    """`config.task` (templated), optional `config.role` and `config.maxMinutes`."""

    def __init__(
        self, settings: HarnessSettings, scope: AgentScope, plugins: RunPlugins
    ) -> None:
        self._settings = settings
        self._scope = scope
        self._plugins = plugins

    def run(
        self, node: Node, inputs: Mapping[str, JsonValue], ctx: NodeContext
    ) -> NodeResult:
        try:
            return self._run(node, ctx)
        except (NodeFailure, NodeWaiting):
            raise
        except Exception as exc:  # the text may hold a secret
            raise NodeFailure("agent_failed", self._plugins.redact(str(exc))) from None

    def _run(self, node: Node, ctx: NodeContext) -> NodeResult:
        task = self._task(node, ctx)
        role = node.config.get("role")
        if role is not None and not isinstance(role, str):
            raise NodeFailure("node_config_invalid", "config.role must be a string")
        minutes = _max_minutes(node)
        remote = self._scope.remote
        # the project's model is a local download: a remote engine serves its own
        model = None if remote is not None else self._scope.model
        if model is not None and model.path is None:
            check_model(model, [])
        engine = remote or local_engine(self._settings.engines)
        reasons = harness_status(
            self._settings.harness, self._settings.sandbox, engine
        ).reasons
        if reasons or engine is None:
            code = reasons[0] if reasons else "engine_not_running"
            message = (
                ENGINE_MESSAGE
                if code == "engine_not_running"
                else f"The agent cannot start ({code})."
            )
            raise NodeFailure(code, message)
        if model is not None:
            check_model(model, self._settings.engines.list_sessions())
        project = folders.project_dir(self._scope.data_dir, self._scope.project_id)
        hooks = self._hooks(project / "control")
        payload: dict[str, object] = {"nodeId": node.id, "task": task}
        if role is not None:
            payload["role"] = role
        before = self._hook(hooks, "run.before_start", payload)
        instructions = self._instructions(
            project / "control", node.id, role, before, ctx
        )
        output = self._run_pi(
            project / "work", engine, task, instructions, minutes, ctx
        )
        self._hook(hooks, "node.completed", {"nodeId": node.id, "output": output})
        return NodeResult(output=output)

    def _task(self, node: Node, ctx: NodeContext) -> str:
        try:
            task = render(node.config.get("task"), ctx.data)
        except TemplateError as error:
            message = self._plugins.redact(str(error))
            raise NodeFailure("template_invalid", message) from None
        if not isinstance(task, str) or not task.strip():
            raise NodeFailure("node_config_invalid", "config.task must be a text")
        if task.startswith("@"):  # pi would read it as a host file
            raise NodeFailure(
                "node_config_invalid", "config.task must not start with @"
            )
        return task

    def _hooks(self, control: Path) -> HookDispatcher:
        try:
            hooks = load_hooks(control)
        except (ValidationError, ValueError, OSError):
            raise NodeFailure(
                "hooks_invalid", "control/hooks.json is not valid."
            ) from None
        return HookDispatcher(hooks, self._settings.hook_runner, self._plugins)

    def _hook(
        self, hooks: HookDispatcher, event: str, payload: Mapping[str, object]
    ) -> HookDecision:
        decision = hooks.run(event, payload)
        if decision.block:
            reason = self._plugins.redact(decision.reason or "blocked by a hook")
            raise NodeFailure("hook_blocked", reason)
        return decision

    def _instructions(
        self,
        control: Path,
        node_id: str,
        role: str | None,
        before: HookDecision,
        ctx: NodeContext,
    ) -> str:
        scan = scan_control(control)
        try:
            composed = scan.compose(Scope(node_id, role))
        except ValueError:
            raise NodeFailure(
                "instructions_invalid", "The node id or role is not a valid file name."
            ) from None
        composed_stripped = composed.text.strip()
        injected: list[str] = []
        redacted_entries: list[tuple[str, bool]] = []
        for text in before.inject:
            redacted = self._plugins.redact(text)
            is_duplicate = bool(
                composed_stripped and redacted.strip() == composed_stripped
            )
            redacted_entries.append((redacted, is_duplicate))
            if not is_duplicate:
                injected.append(redacted)
        self._log_hook_injections(before, redacted_entries, scan, node_id, role, ctx)
        return "\n\n".join(t for t in (composed.text, *injected) if t.strip())

    def _log_hook_injections(
        self,
        decision: HookDecision,
        redacted_entries: list[tuple[str, bool]],
        scan: ControlScan,
        node_id: str,
        role: str | None,
        ctx: NodeContext,
    ) -> None:
        for idx, inj in enumerate(decision.injections):
            if inj.plugin is None:
                continue
            redacted_text, is_duplicate = (
                redacted_entries[idx] if idx < len(redacted_entries) else ("", False)
            )
            if is_duplicate:
                line = f"hook {inj.plugin}: section already in the instructions"
            elif inj.plugin == CONTROL_FILES_PLUGIN_ID and inj.tool == "grep_control":
                line = f"hook {inj.plugin}: {_grep_match_count(redacted_text)} matches"
            elif inj.plugin == CONTROL_FILES_PLUGIN_ID:
                paths = scan.compose(Scope(node_id, role), include_skills=False).files
                source = ", ".join(paths) if paths else "none"
                line = f"hook {inj.plugin}: injected {inj.bytes} bytes from {source}"
            else:
                line = f"hook {inj.plugin}: injected {inj.bytes} bytes"
            ctx.log(self._plugins.redact(line)[:MAX_LOG_CHARS])

    def _run_pi(
        self,
        work: Path,
        engine: Engine,
        task: str,
        instructions: str,
        minutes: int,
        ctx: NodeContext,
    ) -> dict[str, JsonValue]:
        data_dir = self._scope.data_dir
        work = validate_workdir(data_dir, work)
        folder = self._scope.run_dir / uuid.uuid4().hex
        home, agent_dir = folder / "home", folder / "agent"
        home.mkdir(parents=True)
        agent_dir.mkdir()
        collector = _Collector(ctx.log, self._plugins.redact_value)
        before = _files(work)
        try:
            if instructions:
                (agent_dir / INSTRUCTIONS_FILE).write_text(
                    instructions, encoding="utf-8"
                )
            # the id can be a host path (llama-server): it only goes to the server
            model = engine.model or served_model(engine.base_url) or FALLBACK_MODEL
            models = build_models_json(engine.base_url, model, engine.api_key)
            if self._scope.context_size is not None:
                _set_context_window(models, self._scope.context_size)
            write_models_json(agent_dir / "models.json", models)
            sandbox = shim_argv(data_dir, work, self._settings.image)
            env = build_env(agent_dir, home, sandbox, self._settings.host_env)
            argv = build_argv(EXTENSION_PATH, model, task)
            try:
                process = self._settings.harness.start(argv, env, folder)
            except OSError:
                raise NodeFailure(
                    "harness_start_failed", "pi could not start."
                ) from None
            result = drive(process, collector, minutes * 60.0, self._scope.cancelled)
        finally:
            # models.json holds the model id and the remote engine's key
            shutil.rmtree(folder, ignore_errors=True)
            with contextlib.suppress(OSError):  # only when no agent folder is left
                self._scope.run_dir.rmdir()
        if result.cancelled or self._scope.cancelled():
            raise NodeFailure("cancelled", "The run was cancelled.")
        if result.timed_out:
            raise NodeFailure("agent_timeout", f"The agent ran past {minutes} minutes.")
        if collector.reason != "completed":
            reason = self._plugins.redact(str(collector.reason))
            raise NodeFailure("agent_failed", f"The agent did not complete ({reason}).")
        return {
            "final": self._plugins.redact(collector.final)[:MAX_FINAL_CHARS],
            "reason": collector.reason,
            "toolCalls": collector.tool_calls,
            "files": list(_changed(before, _files(work))),
        }


def _set_context_window(models: dict[str, object], context_size: int) -> None:
    """The profile's context size on every model of pi's `models.json`."""
    providers = models.get("providers")
    for provider in providers.values() if isinstance(providers, dict) else ():
        for model in provider.get("models", []) if isinstance(provider, dict) else ():
            if isinstance(model, dict):
                model["contextWindow"] = context_size


def _grep_match_count(text: str) -> int:
    """Count hits in `grep_control` JSON output, tolerating 8 KiB truncation."""
    try:
        parsed = json.loads(text)
    except ValueError:
        return text.count('"path":')
    return len(parsed) if isinstance(parsed, list) else 0
