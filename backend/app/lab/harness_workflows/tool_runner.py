"""Node types `tool` and `plugin`: one plugin tool call behind the approval policy."""

from collections.abc import Mapping

from pydantic import JsonValue

from app.lab.harness_workflows.plugin_access import RunPlugins
from app.lab.harness_workflows.templates import TemplateError, render
from app.lab.workflows.engine import NodeContext, NodeFailure, NodeResult, NodeWaiting
from app.lab.workflows.schema import Node

MAX_ERROR_CHARS = 500


def _text_config(node: Node, key: str) -> str:
    value = node.config.get(key)
    if not isinstance(value, str) or not value:
        raise NodeFailure("node_config_invalid", f"config.{key} must be a string")
    return value


class ToolRunner:
    """`config.pluginId`, `config.tool`, `config.args` (templated)."""

    def __init__(self, plugins: RunPlugins) -> None:
        self._plugins = plugins

    def run(
        self, node: Node, inputs: Mapping[str, JsonValue], ctx: NodeContext
    ) -> NodeResult:
        try:
            return self._run(node, ctx)
        except (NodeFailure, NodeWaiting):
            raise
        except Exception as exc:  # the text may hold a secret
            raise NodeFailure("tool_failed", self._plugins.redact(str(exc))) from None

    def _run(self, node: Node, ctx: NodeContext) -> NodeResult:
        plugin_id = _text_config(node, "pluginId")
        tool = _text_config(node, "tool")
        try:
            args = render(node.config.get("args", {}), ctx.data)
        except TemplateError as error:
            message = self._plugins.redact(str(error))
            raise NodeFailure("template_invalid", message) from None
        if not isinstance(args, dict):
            raise NodeFailure("node_config_invalid", "config.args must be an object")
        manifest = self._plugins.manifest(plugin_id)
        decision = self._plugins.decide(manifest, tool)
        if decision == "deny":
            raise NodeFailure("tool_denied", f"The tool '{tool}' is not allowed.")
        self._plugins.resolve_secrets(manifest)  # also the redaction list
        if decision == "ask":
            self._check_approval(plugin_id, tool, args, ctx.resume)
        result = self._plugins.call(plugin_id, tool, args)
        if not result.ok:
            code = "circuit_open" if result.error == "circuit_open" else "tool_failed"
            detail = result.content[:MAX_ERROR_CHARS]  # already redacted
            raise NodeFailure(code, f"The tool '{tool}' failed: {detail}")
        return NodeResult(output={"content": result.content})

    def _check_approval(
        self, plugin_id: str, tool: str, args: dict[str, JsonValue], answer: JsonValue
    ) -> None:
        """Wait for the user first; then run only on `{approved: true}`."""
        if answer is None:
            fields = {
                "plugin": plugin_id,
                "tool": tool,
                "args": self._plugins.redact_value(args),
            }
            raise NodeWaiting("approval.required", fields)
        if not (isinstance(answer, dict) and answer.get("approved") is True):
            raise NodeFailure("approval_rejected", "The user did not approve the call.")
