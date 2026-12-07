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

from tailorai_agent import download
from tailorai_agent.client import AgentClient, Job
from tailorai_agent.process import STOP_GRACE_S, Child

PYTHON = sys.executable
# -I: ignore PYTHON* variables, user site and cwd; -X utf8: stable output.
PYTHON_FLAGS = ("-I", "-X", "utf8")
PROBE_SCRIPT = str(Path(__file__).with_name("probe.py"))
DOWNLOAD_SCRIPT = str(Path(__file__).with_name("download.py"))
FLUSH_SECONDS = 1.0
MAX_JOB_SECONDS = 6 * 3600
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
    "HF_ENDPOINT",  # where the Hub is (a mirror, or the tests' fake); not a secret
)
# Codes the download process may end with; anything else is a plain failure.
DOWNLOAD_ERRORS = frozenset(
    {
        "invalid_job_params",
        "path_escape",
        "case_collision",
        "too_many_files",
        "too_large",
        "insufficient_disk",
        "repo_not_found",
        "revision_not_found",
        "file_not_found",
        "size_mismatch",
        "checksum_mismatch",
        "download_failed",
    }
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


def data_dir() -> Path:
    """The agent's own folder: downloads never leave it."""
    configured = os.environ.get("TAILORAI_AGENT_DATA")
    return Path(configured) if configured else Path.home() / ".tailorai-agent"


def _model_download(params: dict[str, object]) -> list[str]:
    try:
        download.check_params(params)
    except ValueError as error:
        raise BadParams from error
    request = json.dumps({"params": params, "modelsRoot": str(data_dir() / "models")})
    return [PYTHON, *PYTHON_FLAGS, DOWNLOAD_SCRIPT, request]


COMMANDS: dict[str, Callable[[dict[str, object]], list[str]]] = {
    "echo": _echo,
    "hardware_probe": _hardware_probe,
    "model_download": _model_download,
}


def job_env() -> dict[str, str]:
    """The environment of a job process: the safe keys of the agent's one, and the
    Hub library kept inside the data folder, without telemetry or progress bars."""
    env = {key: os.environ[key] for key in SAFE_ENV_KEYS if key in os.environ}
    env["HF_HOME"] = str(data_dir() / "hf")
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    env["HF_HUB_DISABLE_XET"] = "1"  # plain HTTP: no native helper writing to fd 2
    return env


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
    try:
        for line in process.stdout:
            lines.put(line.rstrip("\r\n"))
    except (ValueError, OSError):
        pass  # the pipe closed under us when the tree was killed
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


class _Stop(Exception):
    """The job must end early: `reason` is `cancelled` or `timeout`."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _follow(
    client: AgentClient, job: Job, lines: queue.Queue[str | None], deadline: float
) -> str:
    """Forward the output until it ends; returns the last line, or raises _Stop."""
    last, is_done = "", False
    while not is_done:
        batch, is_done = _drain(lines)
        last = batch[-1] if batch else last
        # An empty batch still asks the server whether the job must stop.
        for chunk in list(batches(batch)) or [[]]:
            if client.log(job.id, chunk):
                raise _Stop("cancelled")
        if not is_done and time.monotonic() > deadline:
            raise _Stop("timeout")
    return last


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
    undo = _download_undo(job) if job.type == "model_download" else None
    succeeded = False
    try:
        succeeded = _run(client, job, argv)
    finally:
        if undo is not None and not succeeded:
            undo()  # also after a cancel or a timeout, which kill the process


def _download_undo(job: Job) -> Callable[[], None]:
    """What to remove if the download does not succeed, decided before it starts:
    the process is killed on cancel, so it cannot clean up after itself."""
    root, name = data_dir() / "models", str(job.params["targetDirName"])
    existed = os.path.lexists(root / name)
    return lambda: download.clean_up(root, name, existed)


def _run(client: AgentClient, job: Job, argv: list[str]) -> bool:
    """Run the job process and report it; True when it succeeded."""
    limit = min(job.timeout_seconds, MAX_JOB_SECONDS)
    log.info("Running job %s (%s), limit %d s", job.id, job.type, limit)
    lines: queue.Queue[str | None] = queue.Queue()
    try:
        child = Child(argv, job_env())
    except (OSError, ValueError):
        log.warning("Job %s could not start", job.id)
        _fail(client, job, "job_start_failed", "The job process could not start.")
        return False
    reason, last, code = "", "", -1
    try:
        threading.Thread(target=_pump, args=(child.process, lines), daemon=True).start()
        last = _follow(client, job, lines, time.monotonic() + limit)
        code = child.process.wait(STOP_GRACE_S)
    except _Stop as stop:
        reason = stop.reason
    except subprocess.TimeoutExpired:
        reason = "timeout"  # output closed but the process did not exit
    finally:
        child.stop()  # the whole tree, also on errors and KeyboardInterrupt
    if reason == "cancelled":
        log.info("Job %s stopped: the server no longer runs it", job.id)
        client.result(job.id, "cancelled")
        return False
    if reason == "timeout":
        _fail(client, job, "job_timeout", f"The job ran past its {limit} s limit.")
        return False
    return _report(client, job, code, last)


def _report(client: AgentClient, job: Job, code: int, last: str) -> bool:
    if job.type == "model_download":
        return _report_download(client, job, code, last)
    if code != 0:
        _fail(client, job, "job_exit_nonzero", f"The job exited with code {code}.")
        return False
    output: dict[str, object] = {"exitCode": 0}
    if job.type == "hardware_probe":
        try:
            output["hardware"] = json.loads(last)
        except ValueError:
            _fail(client, job, "invalid_probe_output", "The probe printed no JSON.")
            return False
    client.result(job.id, "succeeded", output=output)
    return True


def _report_download(client: AgentClient, job: Job, code: int, last: str) -> bool:
    """The download process ends with one JSON line: its output or its error."""
    try:
        data = json.loads(last)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        _fail(client, job, "job_exit_nonzero", f"The job exited with code {code}.")
        return False
    if code != 0:
        error, message = data.get("error"), data.get("message")
        if error in DOWNLOAD_ERRORS and isinstance(message, str):
            _fail(client, job, str(error), message)
        else:
            _fail(client, job, "job_exit_nonzero", f"The job exited with code {code}.")
        return False
    keys = {"pathName", "size", "sha256"}
    if set(data) != keys:
        _fail(client, job, "invalid_download_output", "The download printed no result.")
        return False
    client.result(job.id, "succeeded", output=data)
    return True
