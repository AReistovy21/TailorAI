"""Let `agy` use its own web tools and nothing else (explain mode of agy_gemini).

agy runs print mode with every tool auto-approved and `--sandbox` does nothing on
Linux, so access is cut in three layers, each enough to stop the others failing:
1. settings (per call, `--settings <file>`): `toolPermission: request-review` makes
   every unlisted tool ask, and a headless ask is denied; the deny rules block the
   file, command, browser, MCP and subagent categories; only search and read_url
   are allowed.
2. the monitor below reads the stream-json events and kills the process when the
   tool list is unknown (a CLI update added something) or a tool outside the
   allow-list goes ACTIVE.
3. the process runs in an empty temp folder with the minimal environment.
Tool parameters and outputs are never logged.
"""

import json
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

# Every tool name agy 1.5.x lists in its `init` event (seen on 2026-12-10).
KNOWN_TOOLS = frozenset(
    {
        "ask_custom_permission", "ask_permission", "ask_question",
        "browser_click_element", "browser_drag_pixel_to_pixel", "browser_get_dom",
        "browser_get_network_request", "browser_input",
        "browser_list_network_requests", "browser_mouse_down", "browser_mouse_up",
        "browser_move_mouse", "browser_press_key", "browser_refresh_page",
        "browser_resize_window", "browser_scroll", "browser_scroll_dom",
        "browser_select_option", "browser_subagent", "call_mcp_tool",
        "capture_browser_console_logs", "capture_browser_screenshot",
        "click_browser_pixel", "command_status", "define_subagent",
        "delete_knowledge", "execute_browser_javascript", "find_by_name", "finish",
        "generate_image", "grep_search", "invoke_subagent", "list_browser_pages",
        "list_dir", "list_permissions", "list_plugin_accounts", "list_resources",
        "manage_inbox", "manage_subagents", "manage_task",
        "multi_replace_file_content", "notebook_edit", "notebook_execution",
        "open_browser_url", "read_browser_page", "read_resource",
        "read_url_content", "replace_file_content", "run_command", "run_workflow",
        "schedule", "search_marketplace", "search_web", "sed_file",
        "send_command_input", "send_message", "view_file", "wait",
        "wait_5_seconds", "write_to_file",
    }
)  # fmt: skip
# The only steps allowed to go ACTIVE: web search and page read (the step names
# that agy streams); anything else, even a harmless one, ends the turn (fail closed).
ALLOWED_STEPS = frozenset({"search_web", "read_url_content", "read_url"})

# Step types with no tool behind them (seen in the streams of the probes).
QUIET_STEPS = frozenset(
    {"user_input", "agent_response", "checkpoint", "system_message", "unknown"}
)

SETTINGS: dict[str, Any] = {
    "toolPermission": "request-review",
    "agentMode": "",
    "permissions": {
        "deny": [
            "command(*)", "read_file(*)", "write_file(*)",
            "edit_file(*)", "view_file(*)", "list_dir(*)", "grep_search(*)",
            "find_by_name(*)", "browser(*)", "mcp(*)", "subagent(*)",
            "execute_url(*)", "download_url(*)",
        ],
        "allow": ["search_web", "read_url(*)"],
    },
}  # fmt: skip


class AgyToolBlockedError(Exception):
    """agy listed an unknown tool or tried one outside the allow-list."""

    code = "agy_tool_blocked"


@contextmanager
def settings_file() -> Iterator[Path]:
    """The settings of one call as a 0600 file in a private temp folder."""
    with tempfile.TemporaryDirectory(prefix="agyset-") as folder:
        path = Path(folder) / "settings.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(SETTINGS, out)
        yield path


# Tools the permission layer is PROVEN to refuse (real probes, Dec 2026): the step
# goes ACTIVE and then ends in ERROR. A model often reaches for read_file to open a
# URL; that attempt is harmless, so it is tolerated a few times instead of ending the
# whole answer. Any other tool outside the allow-list still ends the turn at once.
DENIED_OK = frozenset(
    {
        "read_file",
        "write_file",
        "edit_file",
        "run_command",
        "run_workflow",
        "call_mcp_tool",
    }
)
MAX_DENIED = 3


class AgyMonitor:
    """Reads the stream-json events of ONE agy call and fails closed."""

    def __init__(self) -> None:
        self._pending: dict[Any, str] = {}  # step index -> denied tool in flight
        self._attempts = 0

    def check(self, event: dict[str, Any]) -> None:
        kind = event.get("event")
        if kind == "init":
            tools = (event.get("init") or {}).get("tools")
            if not isinstance(tools, list) or not set(tools) <= KNOWN_TOOLS:
                raise AgyToolBlockedError("agy offers tools this app does not know")
            return
        if kind != "step_update":
            return
        step = event.get("step_update") or {}
        state, name, index = (
            step.get("state"),
            step.get("tool_name"),
            step.get("step_index"),
        )
        if index in self._pending and name in DENIED_OK:
            if state == "DONE":  # the refusal did not happen: the rules are broken
                raise AgyToolBlockedError(f"a denied tool succeeded: tool={name}")
            if state == "ERROR":
                del self._pending[index]
            return
        if state != "ACTIVE":
            return
        is_quiet = step.get("step_type") in QUIET_STEPS and "tool_name" not in step
        if is_quiet or name in ALLOWED_STEPS:
            return
        if name in DENIED_OK:
            self._attempts += 1
            if self._attempts > MAX_DENIED:
                raise AgyToolBlockedError(f"agy kept trying denied tools: tool={name}")
            self._pending[index] = name
            return
        # names only (never parameters), so a false positive can be found
        raise AgyToolBlockedError(
            "agy tried a tool that is not allowed: "
            f"type={step.get('step_type')} tool={name}"
        )
