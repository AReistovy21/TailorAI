"""Runs allowlisted jobs as subprocesses (argument lists, never a shell)."""

import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

from tailorai_agent.client import AgentClient, Job

PYTHON = sys.executable
# -I: ignore PYTHON* variables, user site and cwd; -X utf8: stable output.
PYTHON_FLAGS = ("-I", "-X", "utf8")
PROBE_SCRIPT = str(Path(__file__).with_name("probe.py"))
FLUSH_SECONDS = 1.0
MAX_LINES = 500
MAX_BYTES = 64 * 1024
LINE_MAX = 15000  # 4-byte characters still fit one batch
# Only what a process needs to start: never the agent token or other secrets.
SAFE_ENV_KEYS = (
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "HOME",
    "USERPROFILE",
    "LANG",
    "LC_ALL",
)

log = logging.getLogger(__name__)


class BadParams(Exception):
    """The job's params do not fit its type."""


def _echo(params: dict[str, object]) -> list[str]:
    text = params.get("text", "echo")
    if not isinstance(text, str) or len(text) > LINE_MAX:
        raise BadParams
    return [PYTHON, *PYTHON_FLAGS, "-c", "import sys; print(sys.argv[1])", text]


def _hardware_probe(_: dict[str, object]) -> list[str]:
    return [PYTHON, *PYTHON_FLAGS, PROBE_SCRIPT]


COMMANDS: dict[str, Callable[[dict[str, object]], list[str]]] = {
    "echo": _echo,
    "hardware_probe": _hardware_probe,
}


def job_env() -> dict[str, str]:
    """The environment of a job process: the safe keys of the agent's one."""
    return {key: os.environ[key] for key in SAFE_ENV_KEYS if key in os.environ}


def batches(lines: list[str]) -> Iterator[list[str]]:
    """Split lines into batches the server accepts (500 lines, 64 KB)."""
    batch: list[str] = []
    size = 0
    for line in lines:
        cut = line[:LINE_MAX]
        cost = len(cut.encode())
        if batch and (len(batch) == MAX_LINES or size + cost > MAX_BYTES):
            yield batch
            batch, size = [], 0
        batch.append(cut)
        size += cost
    if batch:
        yield batch


def _pump(process: subprocess.Popen[str], lines: queue.Queue[str | None]) -> None:
    assert process.stdout is not None  # opened with stdout=PIPE
    for line in process.stdout:
        lines.put(line.rstrip("\r\n"))
    lines.put(None)


def _drain(lines: queue.Queue[str | None]) -> tuple[list[str], bool]:
    """Lines read within FLUSH_SECONDS, and whether the output has ended."""
    deadline = time.monotonic() + FLUSH_SECONDS
    out: list[str] = []
    while len(out) < MAX_LINES:
        left = deadline - time.monotonic()
        if left <= 0:
            break
        try:
            line = lines.get(timeout=left)
        except queue.Empty:
            break
        if line is None:
            return out, True
        out.append(line)
    return out, False


def _follow(client: AgentClient, job: Job, lines: queue.Queue[str | None]) -> str:
    """Forward the output; returns the last line, or raises _Cancelled."""
    last, is_done = "", False
    while not is_done:
        batch, is_done = _drain(lines)
        last = batch[-1] if batch else last
        # An empty batch still asks the server whether the user cancelled.
        for chunk in list(batches(batch)) or [[]]:
            if client.log(job.id, chunk):
                raise _Cancelled
    return last


class _Cancelled(Exception):
    pass


def _fail(client: AgentClient, job: Job, code: str, message: str) -> None:
    client.result(job.id, "failed", error={"code": code, "message": message})


def run_job(client: AgentClient, job: Job, allowed: set[str]) -> None:
    """Run one job if both the agent and the server allow its type; report it."""
    command = COMMANDS.get(job.type)
    if command is None or job.type not in allowed:
        log.warning("Refused job %s of a type outside the allowlist", job.id)
        _fail(
            client,
            job,
            "job_type_not_allowed",
            "This agent does not run this job type.",
        )
        return
    try:
        argv = command(job.params)
    except BadParams:
        _fail(client, job, "invalid_job_params", "The job parameters are not valid.")
        return
    log.info("Running job %s (%s)", job.id, job.type)
    lines: queue.Queue[str | None] = queue.Queue()
    process = subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=job_env(),
    )
    threading.Thread(target=_pump, args=(process, lines), daemon=True).start()
    try:
        last = _follow(client, job, lines)
    except _Cancelled:
        log.info("Job %s cancelled by the user", job.id)
        process.kill()
        process.wait()
        client.result(job.id, "cancelled")
        return
    finally:
        if process.poll() is None:
            process.kill()  # never leave a job running after an error
    _report(client, job, process.wait(), last)


def _report(client: AgentClient, job: Job, code: int, last: str) -> None:
    if code != 0:
        _fail(client, job, "job_exit_nonzero", f"The job exited with code {code}.")
        return
    output: dict[str, object] = {"exitCode": 0}
    if job.type == "hardware_probe":
        try:
            output["hardware"] = json.loads(last)
        except ValueError:
            _fail(client, job, "invalid_probe_output", "The probe printed no JSON.")
            return
    client.result(job.id, "succeeded", output=output)
