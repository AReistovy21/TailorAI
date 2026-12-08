"""Native `control-files` plugin: read-only access to a project's `control/` files.

Exposes `read_control_section` and `grep_control` over valid managed control
files only (same rules as `scan_control`: no symlinks, no oversized files, no
suspected secrets, never outside `control/`). No network, no secrets.
"""

import builtins
import json
from collections.abc import Mapping
from pathlib import Path

from app.lab.plugins.manifest import NodeSpec, Permissions, PluginManifest
from app.lab.plugins.markdown_files import Scope, scan_control
from app.lab.plugins.protocols import ToolResult, ToolSpec

CONTROL_FILES_PLUGIN_ID: str = "control-files"
CONTROL_FILES_DESCRIPTION: str = (
    "Read role/node sections and search valid markdown files in control/."
)
MAX_GREP_PATTERN_CHARS: int = 200
MAX_GREP_HITS: int = 50
MAX_GREP_LINE_CHARS: int = 500

_READ_SECTION_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "role": {"type": "string", "maxLength": 100},
        "node": {"type": "string", "maxLength": 100},
    },
}

_GREP_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "pattern": {
            "type": "string",
            "minLength": 1,
            "maxLength": MAX_GREP_PATTERN_CHARS,
        },
        "max": {"type": "integer", "minimum": 1, "maximum": MAX_GREP_HITS},
    },
    "required": ["pattern"],
}


def control_files_manifest() -> PluginManifest:
    """Validated manifest of the native read-only `control-files` plugin."""
    return PluginManifest(
        id=CONTROL_FILES_PLUGIN_ID,
        name="Control files",
        version="1.0.0",
        kind="native",
        capabilities=["tool"],
        nodes=[
            NodeSpec(
                id="read_control_section",
                title="Read control section",
                category="tools",
                input_schema=_READ_SECTION_SCHEMA,
                writes=False,
                destructive=False,
            ),
            NodeSpec(
                id="grep_control",
                title="Search control files",
                category="tools",
                input_schema=_GREP_SCHEMA,
                writes=False,
                destructive=False,
            ),
        ],
        required_secrets=[],
        permissions=Permissions(network_hosts=[], writes=False, destructive=False),
    )


def _fail(error: str, content: str) -> ToolResult:
    return ToolResult(ok=False, content=content, error=error)


class ControlFilesPlugin:
    """Native `Plugin` reading only valid managed files under one `control/` folder."""

    def __init__(self, control_dir: Path) -> None:
        self._control_dir = control_dir
        self._manifest = control_files_manifest()
        self._started = False

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def start(self) -> None:
        self._started = True

    def stop(self) -> None:
        self._started = False

    def health(self) -> bool:
        return self._started

    def list_tools(self) -> builtins.list[ToolSpec]:
        return [
            ToolSpec(
                name="read_control_section",
                description=(
                    "Return composed control instructions for a role and/or node "
                    "(without skills)."
                ),
                input_schema=_READ_SECTION_SCHEMA,
            ),
            ToolSpec(
                name="grep_control",
                description=(
                    "Case-insensitive substring search across valid control/ files."
                ),
                input_schema=_GREP_SCHEMA,
            ),
        ]

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        if name == "read_control_section":
            return self._read_control_section(args)
        if name == "grep_control":
            return self._grep_control(args)
        return _fail("unknown_tool", "The plugin has no such tool.")

    def _read_control_section(self, args: Mapping[str, object]) -> ToolResult:
        role = args.get("role")
        # Hook payloads carry `nodeId`; direct tool calls use `node`.
        node = args.get("node") if "node" in args else args.get("nodeId")
        if role is not None and not isinstance(role, str):
            return _fail("invalid_args", "argument role must be a string")
        if node is not None and not isinstance(node, str):
            return _fail("invalid_args", "argument node must be a string")
        scan = scan_control(self._control_dir)
        try:
            composed = scan.compose(
                Scope(node_id=node, role=role), include_skills=False
            )
        except ValueError:
            return _fail("invalid_args", "invalid node or role")
        return ToolResult(ok=True, content=composed.text)

    def _grep_control(self, args: Mapping[str, object]) -> ToolResult:
        pattern = args.get("pattern")
        if (
            not isinstance(pattern, str)
            or not pattern
            or len(pattern) > MAX_GREP_PATTERN_CHARS
        ):
            return _fail(
                "invalid_args",
                "argument pattern must be a string of 1 to "
                f"{MAX_GREP_PATTERN_CHARS} chars",
            )
        raw_max = args.get("max", MAX_GREP_HITS)
        if isinstance(raw_max, bool) or not isinstance(raw_max, int) or raw_max < 1:
            return _fail("invalid_args", "argument max must be a positive integer")
        limit = min(raw_max, MAX_GREP_HITS)
        needle = pattern.lower()
        scan = scan_control(self._control_dir)
        hits: list[dict[str, object]] = []
        for cf in sorted(scan.files, key=lambda f: f.path):
            for lineno, line in enumerate(
                cf.body.splitlines(), start=cf.body_start_line
            ):
                if needle in line.lower():
                    hits.append(
                        {
                            "path": cf.path,
                            "line": lineno,
                            "text": line[:MAX_GREP_LINE_CHARS],
                        }
                    )
                    if len(hits) >= limit:
                        return ToolResult(ok=True, content=json.dumps(hits))
        return ToolResult(ok=True, content=json.dumps(hits))
