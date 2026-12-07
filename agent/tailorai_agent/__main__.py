"""`python -m tailorai_agent`: connect to the server and run jobs.

Settings: `TAILORAI_URL` (or `--url`) and `TAILORAI_TOKEN` (environment only, so it
never shows in the process list). The token is never printed or logged.
"""

import argparse
import logging
import os
import signal
import sys
import time

import httpx

from tailorai_agent.client import AgentClient, TokenRefused
from tailorai_agent.config import ConfigError, load_config
from tailorai_agent.jobs import COMMANDS, run_job
from tailorai_agent.probe import read_hardware

RETRY_SECONDS = 5
QUICK_NULL_PAUSE_SECONDS = 2

log = logging.getLogger("tailorai_agent")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="tailorai-agent")
    parser.add_argument("--url", help="server address (default: TAILORAI_URL)")
    parser.add_argument(
        "--insecure-dev",
        action="store_true",
        help="allow plain http://localhost, for development only",
    )
    return parser.parse_args(argv)


def _retry_after(error: httpx.HTTPError) -> int:
    if isinstance(error, httpx.HTTPStatusError):
        value = error.response.headers.get("Retry-After", "")
        if value.isdigit():
            return max(int(value), RETRY_SECONDS)
    return RETRY_SECONDS


def _serve(client: AgentClient) -> None:
    allowed: set[str] | None = None
    while True:
        try:
            if allowed is None:
                offered = client.hello(read_hardware(), sorted(COMMANDS))
                allowed = offered & set(COMMANDS)
                log.info("Connected; job types: %s", ", ".join(sorted(allowed)))
            started = time.monotonic()
            job = client.poll()
            if job is not None:
                run_job(client, job, allowed)
            elif time.monotonic() - started < 1:
                time.sleep(QUICK_NULL_PAUSE_SECONDS)  # server busy or another poll open
        except httpx.HTTPError as error:
            allowed = None  # reconnect: read the allowlist again
            wait = _retry_after(error)
            # Only the error type: messages can hold server details, never needed here.
            log.warning(
                "Server call failed (%s), retry in %d s", type(error).__name__, wait
            )
            time.sleep(wait)


def _interrupt(signum: int, _frame: object) -> None:
    raise KeyboardInterrupt  # so every `finally` runs and the job tree is stopped


def install_signal_handlers() -> None:
    """SIGTERM (and SIGHUP on POSIX) behave like Ctrl+C; a Windows kill skips Python."""
    signal.signal(signal.SIGTERM, _interrupt)
    if sys.platform != "win32":
        signal.signal(signal.SIGHUP, _interrupt)


def main(
    argv: list[str] | None = None, transport: httpx.BaseTransport | None = None
) -> int:
    """Run until stopped; 2 when the settings are unsafe or the token is refused."""
    args = _parse(argv)
    install_signal_handlers()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per long poll
    try:
        config = load_config(
            args.url or os.environ.get("TAILORAI_URL"),
            os.environ.get("TAILORAI_TOKEN"),
            args.insecure_dev,
        )
    except ConfigError as error:
        log.error("%s", error)
        return 2
    client = AgentClient(config, transport)
    try:
        _serve(client)
    except TokenRefused:
        log.error(
            "The server refused the token: rotate it in Machines and set it again."
        )
        return 2
    except KeyboardInterrupt:
        log.info("Stopped.")
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
