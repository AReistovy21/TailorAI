"""API shapes of the cloud providers; keys are only ever received, never returned."""

from typing import Annotated

from pydantic import ConfigDict, Field, StringConstraints

from app.core.schemas import ApiModel
from app.lab.machines.providers.protocol import (
    AgentStatus,
    InstanceStatus,
    ModelState,
    ProviderId,
    ProviderMetadata,
    RemoteInstance,
)

type Secret = Annotated[
    str, StringConstraints(min_length=1, max_length=512, pattern=r"^[\x21-\x7E]+$")
]


class ProviderCredentialsWrite(ApiModel):
    model_config = ConfigDict(extra="forbid")

    credentials: dict[str, Secret] = Field(min_length=1, max_length=4)


class ProviderRead(ApiModel):
    id: ProviderId
    display_name: str
    auth_fields: list[str]
    supports_stop_start: bool
    is_connected: bool

    @classmethod
    def from_domain(cls, meta: ProviderMetadata, is_connected: bool) -> "ProviderRead":
        return cls(
            id=meta.id,
            display_name=meta.display_name,
            auth_fields=list(meta.auth_fields),
            supports_stop_start=meta.supports_stop_start,
            is_connected=is_connected,
        )


class ProviderList(ApiModel):
    items: list[ProviderRead]
    total: int


class HostedModelRead(ApiModel):
    name: str
    format: str | None
    engine: str | None
    vram_gb: float | None
    state: ModelState


class RemoteInstanceRead(ApiModel):
    instance_id: str
    provider_id: ProviderId
    name: str
    gpu_name: str | None
    vram_gb: float | None
    status: InstanceStatus
    hourly_cost_usd: float | None
    ssh_host: str | None
    gpu_count: int | None
    ram_gb: float | None
    vcpu_count: int | None
    disk_gb: float | None
    disk_used_gb: float | None
    uptime_seconds: int | None
    cuda_version: str | None
    region: str | None
    network_mbps: int | None
    agent_status: AgentStatus
    models: list[HostedModelRead]

    @classmethod
    def from_domain(cls, instance: RemoteInstance) -> "RemoteInstanceRead":
        return cls(
            instance_id=instance.instance_id,
            provider_id=instance.provider_id,
            name=instance.name,
            gpu_name=instance.gpu_name,
            vram_gb=instance.vram_gb,
            status=instance.status,
            hourly_cost_usd=instance.hourly_cost_usd,
            ssh_host=instance.ssh_host,
            gpu_count=instance.gpu_count,
            ram_gb=instance.ram_gb,
            vcpu_count=instance.vcpu_count,
            disk_gb=instance.disk_gb,
            disk_used_gb=instance.disk_used_gb,
            uptime_seconds=instance.uptime_seconds,
            cuda_version=instance.cuda_version,
            region=instance.region,
            network_mbps=instance.network_mbps,
            agent_status=instance.agent_status,
            models=[
                HostedModelRead(
                    name=m.name,
                    format=m.format,
                    engine=m.engine,
                    vram_gb=m.vram_gb,
                    state=m.state,
                )
                for m in instance.models
            ],
        )


class InstanceList(ApiModel):
    items: list[RemoteInstanceRead]
    total: int
