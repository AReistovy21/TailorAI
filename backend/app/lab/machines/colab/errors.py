"""Domain errors raised by the Colab API client; messages never carry secrets."""

from app.core.errors import DomainError


class ColabError(DomainError):
    """Base error for Google Colab API and runtime proxy failures."""

    status = 502


class ColabAuthError(ColabError):
    """Authentication or authorization rejected by Google Colab (401/403)."""

    status = 401

    def __init__(self, message: str = "Google Colab rejected the credentials.") -> None:
        super().__init__("colab_auth_error", message)


class ColabQuotaError(ColabError):
    """Rate limit, quota exhaustion, or accelerator capacity refusal (429)."""

    status = 429

    def __init__(
        self, message: str = "Google Colab quota or capacity limit reached."
    ) -> None:
        super().__init__("colab_quota_error", message)


class ColabNotFoundError(ColabError):
    """Requested Colab runtime or remote file does not exist (404)."""

    status = 404

    def __init__(
        self, message: str = "The requested Colab runtime or file was not found."
    ) -> None:
        super().__init__("colab_not_found", message)


class ColabUnavailableError(ColabError):
    """Google Colab cannot be reached or returned an unusable response (503)."""

    status = 503

    def __init__(self, message: str = "Google Colab is unavailable right now.") -> None:
        super().__init__("colab_unavailable", message)
