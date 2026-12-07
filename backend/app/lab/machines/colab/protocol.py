"""Protocol and data types for the official Google Colab API client (P11.8k)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal, Protocol

type RuntimeVariant = Literal["VARIANT_CPU", "VARIANT_GPU", "VARIANT_TPU"]
type RuntimeShape = Literal["SHAPE_STANDARD", "SHAPE_HIGHMEM"]


@dataclass(frozen=True)
class RuntimeSpec:
    """One Colab runtime hardware spec and user eligibility."""

    variant: RuntimeVariant
    accelerator: str
    shape: RuntimeShape
    is_eligible: bool


@dataclass(frozen=True)
class RuntimeConnectionInfo:
    """Short-lived proxy connection details returned by Colab."""

    url: str
    token: str = field(repr=False)
    expire_time: datetime


@dataclass(frozen=True)
class ColabRuntime:
    """A provisioned Google Colab runtime."""

    runtime_id: str
    name: str
    variant: RuntimeVariant
    accelerator: str
    shape: RuntimeShape
    connection_info: RuntimeConnectionInfo | None = None
    version: str | None = None


@dataclass(frozen=True)
class ExecutionError:
    """Python exception reported by a Colab Jupyter kernel."""

    name: str
    value: str
    traceback: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionResult:
    """Result of one `execute_code` call.

    When `finished` is False, Colab cut off the call (e.g. 600 s deadline)
    while execution continued; re-attach with the same `session` and
    `execution_id`.
    """

    stdout: str
    stderr: str
    result: str
    finished: bool
    session: str = ""
    execution_id: str = ""
    execution_error: ExecutionError | None = None
    is_output_truncated: bool = False


class ColabApi(Protocol):
    """Minimal Colab API surface needed to run a remote job."""

    def list_runtime_specs(self) -> list[RuntimeSpec]:
        """List available Colab runtime specs and their eligibility."""
        ...

    def list_runtimes(self) -> list[ColabRuntime]:
        """List active Colab runtimes (ids and specs; never includes proxy tokens)."""
        ...

    def create_runtime(
        self,
        accelerator: str | None = None,
        high_ram: bool = False,
        variant: RuntimeVariant | None = None,
    ) -> ColabRuntime:
        """Provision a Colab runtime matching the requested hardware."""
        ...

    def delete_runtime(self, runtime_id: str) -> None:
        """Permanently delete a Colab runtime and its files."""
        ...

    def execute_code(
        self,
        runtime_id: str,
        session: str,
        code: str,
        execution_id: str,
        on_output: Callable[[str], None] | None = None,
    ) -> ExecutionResult:
        """Run Python in a session; re-attach with the same session and execution_id."""
        ...

    def upload(self, runtime_id: str, path: str, data: bytes) -> None:
        """Upload raw bytes to `path` on the runtime via its proxy."""
        ...

    def download(self, runtime_id: str, path: str) -> bytes:
        """Download raw bytes from `path` on the runtime via its proxy."""
        ...

    def download_to(
        self,
        runtime_id: str,
        path: str,
        dest: Path,
        max_bytes: int,
    ) -> tuple[int, str]:
        """Stream raw bytes from `path` to `dest`, returning `(size, sha256_hex)`."""
        ...
