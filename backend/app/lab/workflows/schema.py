"""Workflow graph: nodes, edges and the rules a graph must meet before it runs."""

from collections import defaultdict
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.lab.workflows.expr import ExpressionError, check

NodeType = Literal[
    "trigger", "agent", "tool", "plugin", "router", "merge", "loop", "human"
]

MAX_NODES = 200
MAX_EDGES = 500
MAX_LOOP_ITERATIONS = 100
BODY = "body"
EXIT = "exit"


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class FileBinding(_Model):
    """A file of the project's `control/` folder bound to a node."""

    area: Literal["control"]
    path: str = Field(min_length=1, max_length=255)

    @field_validator("path")
    @classmethod
    def _relative_path(cls, path: str) -> str:
        parts = path.split("/")
        if "\\" in path or ":" in path or path.startswith("/") or ".." in parts:
            raise ValueError("path must be relative, with '/' and without '..'")
        return path


class Node(_Model):
    """One node of the graph; `config` is free per type (loops: maxIterations, exit)."""

    id: str = Field(min_length=1, max_length=64)
    type: NodeType
    title: str = Field(default="", max_length=200)
    config: dict[str, object] = Field(default_factory=dict)
    files: list[FileBinding] = Field(default_factory=list)
    on_error: Literal["fail", "continue"] = "fail"


class Edge(_Model):
    """A directed connection; routers and loops choose edges by `label`."""

    source: str
    target: str
    label: str | None = None


class Workflow(_Model):
    """A whole graph, checked: no cycle except through a `loop` node."""

    nodes: list[Node] = Field(max_length=MAX_NODES)
    edges: list[Edge] = Field(default_factory=list, max_length=MAX_EDGES)

    @model_validator(mode="after")
    def _check_graph(self) -> Self:
        ids = [n.id for n in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate node id")
        known = set(ids)
        for edge in self.edges:
            if edge.source not in known or edge.target not in known:
                raise ValueError(
                    f"edge {edge.source} -> {edge.target} points to an unknown node"
                )
        if not any(n.type == "trigger" for n in self.nodes):
            raise ValueError("a workflow needs at least one trigger node")
        for node in self.nodes:
            if node.type == "loop":
                self._check_loop(node)
        self._check_acyclic()
        return self

    def outgoing(self, node_id: str) -> list[Edge]:
        """Edges leaving `node_id`, in workflow order."""
        return [e for e in self.edges if e.source == node_id]

    def loop_body(self, loop_id: str) -> set[str]:
        """Nodes reachable from the body edge without passing through the loop."""
        targets = [e.target for e in self.outgoing(loop_id) if e.label == BODY]
        children: dict[str, list[str]] = defaultdict(list)
        for edge in self.edges:
            children[edge.source].append(edge.target)
        seen: set[str] = set()
        stack = [t for t in targets if t != loop_id]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(c for c in children[current] if c != loop_id)
        return seen

    def _check_loop(self, loop: Node) -> None:
        limit = loop.config.get("maxIterations")
        if type(limit) is not int or not 1 <= limit <= MAX_LOOP_ITERATIONS:
            raise ValueError(
                f"loop {loop.id}: maxIterations must be 1..{MAX_LOOP_ITERATIONS}"
            )
        exit_expr = loop.config.get("exit")
        if not isinstance(exit_expr, str) or not exit_expr.strip():
            raise ValueError(f"loop {loop.id}: an exit condition is required")
        try:
            check(exit_expr)
        except ExpressionError as exc:
            raise ValueError(f"loop {loop.id}: exit condition refused: {exc}") from exc
        labels = [e.label for e in self.outgoing(loop.id)]
        for label in (BODY, EXIT):
            if labels.count(label) != 1:
                raise ValueError(f"loop {loop.id} needs exactly one '{label}' edge")
        if len(labels) != 2:
            raise ValueError(
                f"loop {loop.id} may only have a 'body' and an 'exit' edge"
            )
        body = self.loop_body(loop.id)
        if not body:
            raise ValueError(
                f"loop {loop.id}: the 'body' edge must not point to the loop"
            )
        for edge in self.edges:
            from_body = edge.source in body or (
                edge.source == loop.id and edge.label == BODY
            )
            if edge.target in body and not from_body:
                raise ValueError(
                    f"loop {loop.id}: an edge enters the loop body from outside"
                )

    def _check_acyclic(self) -> None:
        loops = {n.id for n in self.nodes if n.type == "loop"}
        edges = [e for e in self.edges if not (e.source in loops and e.label == BODY)]
        indegree = {n.id: 0 for n in self.nodes}
        for edge in edges:
            indegree[edge.target] += 1
        ready = [n for n, d in indegree.items() if d == 0]
        visited = 0
        while ready:
            current = ready.pop()
            visited += 1
            for edge in edges:
                if edge.source == current:
                    indegree[edge.target] -= 1
                    if indegree[edge.target] == 0:
                        ready.append(edge.target)
        if visited != len(indegree):
            raise ValueError(
                "the graph has a cycle that does not pass through a loop node"
            )
