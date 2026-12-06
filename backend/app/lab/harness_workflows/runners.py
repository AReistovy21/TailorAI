"""Node runners of a workflow run: the router; agent, tool and plugin come later."""

from collections.abc import Mapping

from pydantic import JsonValue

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


def build_runners() -> dict[str, NodeRunner]:
    """Runners by node type; the step that adds agent, tool and plugin plugs in here."""
    return {"router": RouterRunner()}
