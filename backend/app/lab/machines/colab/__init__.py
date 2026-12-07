"""Official Google Colab API client (P11.8k)."""

from app.lab.machines.colab.client import DEFAULT_BASE_URL, HttpColabApi
from app.lab.machines.colab.errors import (
    ColabAuthError,
    ColabError,
    ColabNotFoundError,
    ColabQuotaError,
    ColabUnavailableError,
)
from app.lab.machines.colab.protocol import (
    ColabApi,
    ColabRuntime,
    ExecutionError,
    ExecutionResult,
    RuntimeConnectionInfo,
    RuntimeShape,
    RuntimeSpec,
    RuntimeVariant,
)

__all__ = [
    "ColabApi",
    "ColabAuthError",
    "ColabError",
    "ColabNotFoundError",
    "ColabQuotaError",
    "ColabRuntime",
    "ColabUnavailableError",
    "DEFAULT_BASE_URL",
    "ExecutionError",
    "ExecutionResult",
    "HttpColabApi",
    "RuntimeConnectionInfo",
    "RuntimeShape",
    "RuntimeSpec",
    "RuntimeVariant",
]
