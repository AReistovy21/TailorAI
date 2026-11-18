"""Domain errors of model downloads."""

from app.core.errors import ConflictError, NotFoundError, UnprocessableError


class WeightFileNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("weight_file_not_found", "The model has no such weight file.")


class DownloadNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("download_not_found", "Download not found.")


class HashUnavailableError(UnprocessableError):
    def __init__(self) -> None:
        super().__init__(
            "hash_unavailable", "The Hub gives no SHA-256 for this file; it is refused."
        )


class DownloadAlreadyRunningError(ConflictError):
    def __init__(self) -> None:
        super().__init__(
            "download_already_running", "This file is already being downloaded."
        )
