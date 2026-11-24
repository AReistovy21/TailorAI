"""A provider that keeps its instances in memory; the shared test double."""

import dataclasses

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    OperationNotSupportedError,
)
from app.lab.machines.providers.protocol import (
    ConnectionInfo,
    Credentials,
    InstanceStatus,
    ProviderAccountStatus,
    ProviderId,
    ProviderMetadata,
    RemoteInstance,
)

GOOD_KEY = "good-key"


class FakeProvider:
    def __init__(self, provider_id: ProviderId = "runpod", stop_start: bool = True):
        self._meta = ProviderMetadata(
            provider_id, provider_id.title(), ("api_key",), stop_start
        )
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.instances = {
            "i-1": RemoteInstance(
                "i-1", provider_id, "box", "RTX 4090", 24.0, "stopped", 0.4, None
            )
        }

    def metadata(self) -> ProviderMetadata:
        return self._meta

    def validate_credentials(self, creds: Credentials) -> ProviderAccountStatus:
        self.calls.append(("validate", dict(creds)))
        return ProviderAccountStatus(is_valid=creds.get("api_key") == GOOD_KEY)

    def list_instances(self, creds: Credentials) -> list[RemoteInstance]:
        self.calls.append(("list", dict(creds)))
        return list(self.instances.values())

    def start_instance(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        self.calls.append(("start", dict(creds)))
        return self._set_status(instance_id, "running")

    def stop_instance(self, creds: Credentials, instance_id: str) -> None:
        self.calls.append(("stop", dict(creds)))
        if not self._meta.supports_stop_start:
            raise OperationNotSupportedError()
        self._set_status(instance_id, "stopped")

    def get_connection_info(
        self, creds: Credentials, instance_id: str
    ) -> ConnectionInfo:
        self._get(instance_id)
        return ConnectionInfo(kind="ssh", host="203.0.113.7", port=22, username="root")

    def _get(self, instance_id: str) -> RemoteInstance:
        instance = self.instances.get(instance_id)
        if instance is None:
            raise InstanceNotFoundError()
        return instance

    def _set_status(self, instance_id: str, status: InstanceStatus) -> RemoteInstance:
        updated = dataclasses.replace(self._get(instance_id), status=status)
        self.instances[instance_id] = updated
        return updated
