"""What every cloud GPU provider adapter must implement (D9)."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

type ProviderId = Literal["runpod", "vastai", "modal"]
type InstanceStatus = Literal["running", "stopped", "starting", "error"]
type Credentials = Mapping[str, str]


@dataclass(frozen=True)
class ProviderMetadata:
    id: ProviderId
    display_name: str
    # Names of the secret fields the user types, e.g. ("api_key",).
    auth_fields: tuple[str, ...]
    # False for providers whose instances are created and destroyed (Modal Sandbox).
    supports_stop_start: bool


@dataclass(frozen=True)
class ProviderAccountStatus:
    is_valid: bool
    label: str | None = None
    balance_usd: float | None = None


type AgentStatus = Literal["ready", "busy", "offline"]
type ModelState = Literal["serving", "idle", "loading"]


@dataclass(frozen=True)
class HostedModel:
    """A model loaded on the instance's GPU; only the agent (P11.2) reports it."""

    name: str
    format: str | None = None
    engine: str | None = None
    vram_gb: float | None = None
    state: ModelState = "idle"


@dataclass(frozen=True)
class RemoteInstance:
    instance_id: str
    provider_id: ProviderId
    name: str
    gpu_name: str | None
    vram_gb: float | None
    status: InstanceStatus
    hourly_cost_usd: float | None
    ssh_host: str | None
    # Optional details: each stays None when the provider does not report it.
    gpu_count: int | None = None
    ram_gb: float | None = None
    vcpu_count: int | None = None
    disk_gb: float | None = None
    disk_used_gb: float | None = None
    uptime_seconds: int | None = None
    cuda_version: str | None = None
    region: str | None = None
    network_mbps: int | None = None
    # No agent exists before P11.2, so every instance is "offline" until then.
    agent_status: AgentStatus = "offline"
    models: tuple[HostedModel, ...] = ()


@dataclass(frozen=True)
class ConnectionInfo:
    kind: Literal["ssh", "sandbox"]
    host: str | None = None
    port: int | None = None
    username: str | None = None


class MachineProvider(Protocol):
    """One cloud provider. Stateless: the keys come with every call.

    Failures raise the errors of `providers.errors`, never the provider's own.
    """

    def metadata(self) -> ProviderMetadata: ...

    def validate_credentials(self, creds: Credentials) -> ProviderAccountStatus:
        """Check the keys with the provider; invalid keys give `is_valid=False`."""
        ...

    def list_instances(self, creds: Credentials) -> list[RemoteInstance]: ...

    def start_instance(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        """Start a stopped instance (or create the Sandbox on Modal). Costs money."""
        ...

    def stop_instance(self, creds: Credentials, instance_id: str) -> None:
        """Stop the instance so it stops billing GPU time."""
        ...

    def get_connection_info(
        self, creds: Credentials, instance_id: str
    ) -> ConnectionInfo: ...
