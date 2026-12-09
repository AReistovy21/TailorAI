"""Find the user's own `agy` CLI (Gemini via its login); runs through claude_cli.run."""

import shutil

from app.core.claude_cli import ClaudeCliError

# Print mode only: plan mode and sandbox keep the agent from changing files or
# running commands; the prompt reaches agy as `-p=<text>` (it has no stdin mode).
BASE_ARGS = (
    "--mode=plan",
    "--sandbox",
    "--disable-slash-commands",
    "--output-format=stream-json",
)


def is_available() -> bool:
    return shutil.which("agy") is not None


def command() -> list[str]:
    path = shutil.which("agy")
    if path is None:
        raise ClaudeCliError("agy CLI not found")
    return [path]
