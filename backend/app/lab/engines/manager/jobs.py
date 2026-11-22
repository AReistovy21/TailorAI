"""Job handlers of the engine manager: install an engine, start an engine."""

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.errors import (
    ChecksumMismatchError,
    DownloadRefusedError,
    EngineStartError,
    ExecutableNotFoundError,
    InstallCancelledError,
    InstallCommandError,
    NotExecutableError,
    UnsafeArchiveError,
    UnsupportedPlatformError,
)
from app.lab.engines.manager.manager import EngineManager

INSTALL_KIND = "engine_install"
START_KIND = "engine_start"

# Messages never carry paths or tool output.
_FAILURES: dict[type[Exception], tuple[str, str]] = {
    ChecksumMismatchError: (
        "checksum_mismatch",
        "The download does not match its SHA-256.",
    ),
    DownloadRefusedError: ("download_refused", "The download was refused."),
    UnsafeArchiveError: ("unsafe_archive", "The archive is not safe to unpack."),
    UnsupportedPlatformError: ("unsupported_platform", "No build for this machine."),
    NotExecutableError: ("not_executable", "The file cannot be run here."),
    ExecutableNotFoundError: ("executable_not_found", "The engine has no executable."),
    InstallCommandError: ("install_command_failed", "The install command failed."),
    EngineStartError: ("engine_start_failed", "The engine did not become ready."),
    InstallCancelledError: ("install_cancelled", "The install was cancelled."),
}


def _failure(error: Exception, fallback: tuple[str, str]) -> JobFailure:
    if isinstance(error, DomainError):
        return JobFailure(error.code, error.message)
    code, message = _FAILURES.get(type(error), fallback)
    return JobFailure(code, message)


def install_handler(manager: EngineManager, engine_id: str) -> JobHandler:
    def handler(ctx: JobContext) -> None:
        try:
            manager.install_remote_engine(engine_id, ctx.log, ctx.is_cancelled)
        except Exception as error:  # noqa: BLE001  # mapped to a code, text never shown
            raise _failure(
                error, ("engine_install_failed", "The engine could not be installed.")
            ) from None

    return handler


def start_handler(
    manager: EngineManager, engine_id: str, model_path: str, config: InferenceConfig
) -> JobHandler:
    def handler(ctx: JobContext) -> None:
        try:
            manager.start_engine(
                engine_id, model_path, config, ctx.log, ctx.is_cancelled
            )
        except Exception as error:  # noqa: BLE001  # mapped to a code, text never shown
            raise _failure(
                error, ("engine_start_failed", "The engine could not start.")
            ) from None

    return handler
