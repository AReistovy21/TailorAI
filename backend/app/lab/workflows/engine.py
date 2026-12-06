"""Runs a checked `Workflow` step by step and reports every change as an event.

All the run's mutable data lives in `RunState`, so a stored state can be
restored into a new engine and resumed (a paused `human` node).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from pydantic.alias_generators import to_camel

from app.lab.workflows.expr import ExpressionError, evaluate
from app.lab.workflows.schema import BODY, EXIT, Edge, Node, Workflow

MAX_EXECUTIONS = 1000

NodeStatus = Literal["idle", "running", "waiting_input", "success", "error", "skipped"]
RunStatus = Literal["running", "waiting_input", "success", "error", "cancelled"]
EdgeStatus = Literal["pending", "taken", "dead"]
_DONE: frozenset[str] = frozenset({"success", "error", "skipped"})

Event = dict[str, object]


class WorkflowError(ValueError):
    """The caller asked for something the run cannot do."""


@dataclass(frozen=True)
class NodeResult:
    """What a runner returns; routers set `label` to choose their outgoing edge."""

    output: JsonValue = None
    label: str | None = None


@dataclass(frozen=True)
class NodeContext:
    """Read-only run data (`input`, `nodes`, `loops`), a log sink, a resume answer."""

    data: Mapping[str, object]
    log: Callable[[str], None]
    resume: JsonValue = None  # the user's answer when a waiting node runs again


class NodeRunner(Protocol):
    """Executes one node of a given type."""

    def run(
        self, node: Node, inputs: Mapping[str, JsonValue], ctx: NodeContext
    ) -> NodeResult:
        """Run `node` with the outputs of its predecessors, keyed by node id."""
        ...


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class NodeState(_Model):
    """State of one node; `iteration` is used by loop nodes only."""

    status: NodeStatus = "idle"
    iteration: int = 0


class RunError(_Model):
    """Why a run ended in error."""

    code: str
    message: str
    node_id: str | None = None


class RunState(_Model):
    """Everything needed to continue a run; serializes to JSON."""

    status: RunStatus = "running"
    seq: int = 0
    executions: int = 0
    trigger_input: JsonValue = None
    nodes: dict[str, NodeState] = Field(default_factory=dict)
    outputs: dict[str, JsonValue] = Field(default_factory=dict)
    edges: list[EdgeStatus] = Field(default_factory=list)
    error: RunError | None = None


class NodeFailure(Exception):
    """A runner failure with its error code (`tool_denied`, `engine_not_running`)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class NodeWaiting(Exception):  # noqa: N818  # a pause, not an error
    """A runner pauses its node for the user; `event` and `fields` are emitted."""

    def __init__(self, event: str, fields: Mapping[str, object]) -> None:
        super().__init__(event)
        self.event = event
        self.fields = dict(fields)


class WorkflowEngine:
    """Sequential, deterministic workflow runner (one node at a time, in node order)."""

    # shortcut: branches run one by one; parallel branches wait for a later step.

    def __init__(
        self,
        runners: Mapping[str, NodeRunner],
        emit: Callable[[Event], None],
        clock: Callable[[], datetime],
    ) -> None:
        self._runners = runners
        self._emit = emit
        self._clock = clock
        self._workflow: Workflow | None = None
        self._state = RunState()
        self._bodies: dict[str, set[str]] = {}
        self._cancel_requested = False

    @property
    def state(self) -> RunState:
        """The current run state."""
        return self._state

    def run(self, workflow: Workflow, trigger_input: JsonValue) -> RunState:
        """Start a run and execute until it finishes or a `human` node waits."""
        self._load(
            workflow,
            RunState(
                trigger_input=trigger_input,
                nodes={n.id: NodeState() for n in workflow.nodes},
                edges=["pending"] * len(workflow.edges),
            ),
        )
        self._event("run.started")
        self._advance()
        return self._state

    def restore(self, workflow: Workflow, state: RunState) -> None:
        """Load a stored run so it can be resumed or cancelled."""
        self._load(workflow, state)

    def resume(self, node_id: str, data: JsonValue) -> RunState:
        """Give a waiting `human` node its answer and continue the run."""
        node_state = self._state.nodes.get(node_id)
        if self._state.status != "waiting_input" or node_state is None:
            raise WorkflowError(f"node {node_id} is not waiting for input")
        if node_state.status != "waiting_input":
            raise WorkflowError(f"node {node_id} is not waiting for input")
        self._state.status = "running"
        node = self._node(node_id)
        if node.type == "human":
            self._succeed(node, NodeResult(output=data))
        else:
            self._call(node, data)
        self._advance()
        return self._state

    def cancel(self) -> None:
        """Stop after the current node; a waiting run ends at once."""
        self._cancel_requested = True
        if self._state.status == "waiting_input":
            self._finish("cancelled")

    # --- scheduling -----------------------------------------------------------

    def _load(self, workflow: Workflow, state: RunState) -> None:
        self._workflow = workflow
        self._state = state
        self._bodies = {
            n.id: workflow.loop_body(n.id) for n in workflow.nodes if n.type == "loop"
        }
        self._cancel_requested = False

    def _wf(self) -> Workflow:
        if self._workflow is None:
            raise WorkflowError("no run loaded")
        return self._workflow

    def _node(self, node_id: str) -> Node:
        return next(n for n in self._wf().nodes if n.id == node_id)

    def _advance(self) -> None:
        while self._state.status == "running":
            if self._cancel_requested:
                self._finish("cancelled")
                return
            if not self._step():
                self._finish("success")

    def _step(self) -> bool:
        """Do the first possible action in node order; False when nothing is left."""
        for node in self._wf().nodes:
            status = self._state.nodes[node.id].status
            if status == "running" and node.type == "loop":
                if all(
                    self._state.nodes[b].status in _DONE for b in self._bodies[node.id]
                ):
                    self._end_iteration(node)
                    return True
                continue
            if status != "idle":
                continue
            incoming = self._incoming(node)
            if any(self._state.edges[i] == "pending" for i in incoming):
                continue
            if any(self._state.edges[i] == "taken" for i in incoming) or (
                not incoming and node.type == "trigger"
            ):
                self._execute(node)
            else:
                self._skip(node)
            return True
        return False

    def _incoming(self, node: Node) -> list[int]:
        """Indexes of the edges a node waits for (a loop ignores its back edges)."""
        body = self._bodies.get(node.id, set())
        return [
            i
            for i, e in enumerate(self._wf().edges)
            if e.target == node.id and e.source not in body
        ]

    def _skip(self, node: Node) -> None:
        self._state.nodes[node.id].status = "skipped"
        self._set_outgoing(node, lambda _e: False)

    def _set_outgoing(self, node: Node, is_taken: Callable[[Edge], bool]) -> None:
        for i, edge in enumerate(self._wf().edges):
            if edge.source == node.id:
                self._state.edges[i] = "taken" if is_taken(edge) else "dead"

    # --- execution ------------------------------------------------------------

    def _count_execution(self, node: Node) -> bool:
        if self._state.executions >= MAX_EXECUTIONS:
            message = f"more than {MAX_EXECUTIONS} node executions in one run"
            self._fail(
                RunError(code="execution_limit", message=message, node_id=node.id)
            )
            return False
        self._state.executions += 1
        return True

    def _execute(self, node: Node) -> None:
        if not self._count_execution(node):
            return
        self._state.nodes[node.id].status = "running"
        self._event("node.started", nodeId=node.id)
        if node.type == "loop":
            self._start_iteration(node, 1)
            return
        if node.type == "human":
            self._state.nodes[node.id].status = "waiting_input"
            self._state.status = "waiting_input"
            return
        self._call(node, None)

    def _call(self, node: Node, resume: JsonValue) -> None:
        inputs = {
            self._wf().edges[i].source: self._state.outputs.get(
                self._wf().edges[i].source
            )
            for i in self._incoming(node)
            if self._state.edges[i] == "taken"
        }
        try:
            result = self._run_node(node, inputs, resume)
        except NodeWaiting as wait:
            self._state.nodes[node.id].status = "waiting_input"
            self._state.status = "waiting_input"
            self._event(wait.event, nodeId=node.id, **wait.fields)
            return
        except NodeFailure as exc:
            if self._cancel_requested:  # the runner stopped because of the cancel
                self._finish("cancelled")
                return
            self._node_error(node, exc.code, str(exc))
            return
        self._succeed(node, result)

    def _run_node(
        self, node: Node, inputs: dict[str, JsonValue], resume: JsonValue
    ) -> NodeResult:
        if node.type == "trigger":
            return NodeResult(output=self._state.trigger_input)
        if node.type == "merge":
            return NodeResult(output=dict(inputs))
        runner = self._runners.get(node.type)
        if runner is None:
            raise NodeFailure("no_runner", f"no runner for node type '{node.type}'")
        ctx = NodeContext(
            data=self._context(),
            log=lambda message: self._event(
                "node.log", nodeId=node.id, message=message
            ),
            resume=resume,
        )
        try:
            result = runner.run(node, inputs, ctx)
        except (NodeFailure, NodeWaiting):
            raise
        except Exception as exc:  # a runner failure becomes a node error, never a crash
            raise NodeFailure("node_failed", str(exc) or type(exc).__name__) from exc
        if node.type == "router" and not any(
            e.label == result.label for e in self._wf().outgoing(node.id)
        ):
            raise NodeFailure(
                "node_failed", f"router chose '{result.label}', no edge has it"
            )
        return result

    def _succeed(self, node: Node, result: NodeResult) -> None:
        self._state.nodes[node.id].status = "success"
        self._state.outputs[node.id] = result.output
        self._event(
            "node.completed", nodeId=node.id, output=result.output, label=result.label
        )
        if node.type == "router":
            self._set_outgoing(node, lambda e: e.label == result.label)
        else:
            self._set_outgoing(node, lambda _e: True)

    def _node_error(self, node: Node, code: str, message: str) -> None:
        self._state.nodes[node.id].status = "error"
        self._event("node.error", nodeId=node.id, code=code, message=message)
        if node.on_error == "continue" and node.type != "loop":
            self._state.outputs[node.id] = None
            self._set_outgoing(node, lambda _e: True)
            return
        self._fail(RunError(code=code, message=message, node_id=node.id))

    # --- loops ----------------------------------------------------------------

    def _start_iteration(self, loop: Node, iteration: int) -> None:
        body = self._bodies[loop.id]
        self._state.nodes[loop.id].iteration = iteration
        for node_id in body:
            self._state.nodes[node_id] = NodeState()
        for i, edge in enumerate(self._wf().edges):
            if edge.source in body:
                self._state.edges[i] = "pending"
            elif edge.source == loop.id:
                self._state.edges[i] = "taken" if edge.label == BODY else "pending"
        self._event("node.step", nodeId=loop.id, iter=iteration, max=self._limit(loop))

    def _end_iteration(self, loop: Node) -> None:
        iteration = self._state.nodes[loop.id].iteration
        data = {
            **self._context(),
            "loop": {"iter": iteration, "max": self._limit(loop)},
        }
        try:
            done = bool(evaluate(str(loop.config["exit"]), data))
        except ExpressionError as exc:
            self._node_error(loop, "node_failed", f"exit condition failed: {exc}")
            return
        if done:
            self._state.nodes[loop.id].status = "success"
            self._state.outputs[loop.id] = {"iterations": iteration}
            self._event(
                "node.completed", nodeId=loop.id, output={"iterations": iteration}
            )
            self._set_outgoing(loop, lambda e: e.label == EXIT)
            return
        if iteration >= self._limit(loop):
            message = (
                f"loop stopped after {iteration} iterations without meeting its exit"
            )
            self._node_error(loop, "loop_limit", message)
            return
        if self._count_execution(loop):
            self._start_iteration(loop, iteration + 1)

    def _limit(self, loop: Node) -> int:
        limit = loop.config["maxIterations"]
        if not isinstance(limit, int):
            raise WorkflowError(f"loop {loop.id} has no valid maxIterations")
        return limit

    # --- context and events ---------------------------------------------------

    def _context(self) -> dict[str, object]:
        loops = {
            n.id: {"iter": self._state.nodes[n.id].iteration, "max": self._limit(n)}
            for n in self._wf().nodes
            if n.type == "loop"
        }
        return {
            "input": self._state.trigger_input,
            "nodes": self._state.outputs,
            "loops": loops,
        }

    def _fail(self, error: RunError) -> None:
        self._state.error = error
        self._finish("error")

    def _finish(self, status: Literal["success", "error", "cancelled"]) -> None:
        self._state.status = status
        fields: dict[str, object] = {"status": status}
        if self._state.error is not None:
            fields["error"] = self._state.error.model_dump(by_alias=True)
        self._event("run.finished", **fields)

    def _event(self, kind: str, **fields: object) -> None:
        self._state.seq += 1
        self._emit(
            {
                "seq": self._state.seq,
                "type": kind,
                "at": self._clock().isoformat(),
                **fields,
            }
        )
