"""Node runners of a workflow run: router, agent, tool and plugin."""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import JsonValue

from app.core.hf_token.crypto import TokenCipher
from app.lab.harness_workflows.agent_runner import (
    AgentRunner,
    AgentScope,
    HarnessSettings,
)
from app.lab.harness_workflows.plugin_access import McpLauncher, RunPlugins
from app.lab.harness_workflows.tool_runner import ToolRunner
from app.lab.plugins.registry import PluginRegistry
from app.lab.workflows.engine import NodeContext, NodeResult, NodeRunner
from app.lab.workflows.expr import evaluate
from app.lab.workflows.schema import Node


class RouterRunner:
    """Evaluates `config.expression` over the run data; the result is the label."""

    def run(
        self, node: Node, inputs: Mapping[str, JsonValue], ctx: NodeContext
    ) -> NodeResult:
        expression = node.config.get("expression")
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError("a router needs an expression")
        value = evaluate(expression, ctx.data)
        label = str(value).lower() if isinstance(value, bool) else str(value)
        return NodeResult(output={"label": label}, label=label)


@dataclass(frozen=True)
class RunnerDeps:
    """App-wide dependencies of the runners, built once in the app factory."""

    harness: HarnessSettings
    registry: PluginRegistry  # plugins shared by every run (none ship yet)
    launcher: McpLauncher
    cipher: TokenCipher | None  # decrypts the stored plugin secrets


def build_runners(
    harness: HarnessSettings, scope: AgentScope, plugins: RunPlugins
) -> dict[str, NodeRunner]:
    """Runners by node type for one run."""
    tools = ToolRunner(plugins)
    return {
        "router": RouterRunner(),
        "agent": AgentRunner(harness, scope, plugins),
        "tool": tools,
        "plugin": tools,
    }
