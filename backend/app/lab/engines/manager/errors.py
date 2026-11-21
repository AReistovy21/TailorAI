"""Errors of the engine manager; messages never carry paths or output of tools."""

from app.core.errors import ConflictError, NotFoundError, UnprocessableError


class InvalidCatalogError(ValueError):
    """The catalog file is malformed; the message names the field."""


class UnsafeArchiveError(Exception):
    """The archive would write outside the target, links elsewhere or is too big."""


class ChecksumMismatchError(Exception):
    """The downloaded file does not match the SHA-256 of the catalog."""


class DownloadRefusedError(Exception):
    """The URL or a redirect leaves the trusted hosts, or the file is too big."""


class UnsupportedPlatformError(Exception):
    """The catalog has no build of this engine for this machine."""


class NotExecutableError(Exception):
    """The file cannot be run on this operating system."""


class ExecutableNotFoundError(Exception):
    """The executable named by the catalog is not in the unpacked engine."""


class InstallCommandError(Exception):
    """`uv` or `docker` failed."""


class InstallCancelledError(Exception):
    """The job was cancelled while the engine was being installed."""


class InvalidLaunchTemplateError(ValueError):
    """The launch arguments use an unknown placeholder."""


class EngineStartError(Exception):
    """The engine process did not become healthy."""


class EngineNotInCatalogError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("engine_not_in_catalog", "The catalog has no such engine.")


class EngineNotInstalledYetError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("engine_not_found", "This engine is not installed.")


class SessionNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("session_not_found", "No such running engine.")


class EngineAlreadyInstalledError(ConflictError):
    def __init__(self) -> None:
        super().__init__("engine_already_installed", "This engine is installed.")


class InvalidLocalEngineError(UnprocessableError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_local_engine", message)


class ModelOutsideFolderError(UnprocessableError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_model_file", "The model must be inside the models folder."
        )


class ModelFormatUnsupportedError(UnprocessableError):
    def __init__(self) -> None:
        super().__init__(
            "model_format_unsupported", "This engine cannot load that kind of model."
        )


class ModelFileMissingError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("model_file_not_found", "The model file does not exist.")
