"""Vast.ai adapter (P11.8d): REST API with a bearer key, urllib only."""

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    ProviderUnavailableError,
)
from app.lab.machines.providers.protocol import (
    ConnectionInfo,
    Credentials,
    InstanceStatus,
    MachineProvider,
    ProviderAccountStatus,
    ProviderMetadata,
    RemoteInstance,
)

BASE_URL = "https://console.vast.ai"
TIMEOUT_SECONDS = 15
MAX_PAGES = 20  # stops a server that never ends its pages
_STATUS: dict[str, InstanceStatus] = {
    "running": "running",
    "exited": "stopped",
    "stopped": "stopped",
    "loading": "starting",
    "created": "starting",
    "scheduling": "starting",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key is sent to the provider's own origin only, so redirects are refused."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class VastAiProvider:
    """Vast.ai instances; the API key comes in `creds["api_key"]` on every call."""

    def __init__(self, base_url: str = BASE_URL) -> None:
        self._base_url = base_url

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            id="vastai",
            display_name="Vast.ai",
            auth_fields=("api_key",),
            supports_stop_start=True,
        )

    def validate_credentials(self, creds: Credentials) -> ProviderAccountStatus:
        try:
            data = self._call(creds, "GET", "/api/v0/users/current")
        except InvalidProviderCredentialsError:
            return ProviderAccountStatus(is_valid=False)
        balance = data.get("balance")
        email = data.get("email")
        return ProviderAccountStatus(
            is_valid=True,
            label=email if isinstance(email, str) else None,
            balance_usd=float(balance) if isinstance(balance, int | float) else None,
        )

    def list_instances(self, creds: Credentials) -> list[RemoteInstance]:
        found: list[RemoteInstance] = []
        path = "/api/v1/instances"
        for _ in range(MAX_PAGES):
            data = self._call(creds, "GET", path)
            items = data.get("instances")
            if not isinstance(items, list):
                raise ProviderUnavailableError
            found.extend(_to_instance(item) for item in items)
            token = data.get("next_token")
            if not isinstance(token, str) or not token:
                break
            path = f"/api/v1/instances?after_token={urllib.parse.quote(token)}"
        return found

    def start_instance(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        self._call(creds, "PUT", _instance_path(instance_id), {"state": "running"})
        return self._get(creds, instance_id)

    def stop_instance(self, creds: Credentials, instance_id: str) -> None:
        self._call(creds, "PUT", _instance_path(instance_id), {"state": "stopped"})

    def get_connection_info(
        self, creds: Credentials, instance_id: str
    ) -> ConnectionInfo:
        raw = self._get_raw(creds, instance_id)
        item = _to_instance(raw)
        port = raw.get("ssh_port")
        if item.status != "running":
            return ConnectionInfo(kind="ssh", username="root")
        return ConnectionInfo(
            kind="ssh",
            host=item.ssh_host,
            port=port if isinstance(port, int) else None,
            username="root",
        )

    def _get(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        return _to_instance(self._get_raw(creds, instance_id))

    def _get_raw(self, creds: Credentials, instance_id: str) -> dict[str, object]:
        item = self._call(creds, "GET", _instance_path(instance_id)).get("instances")
        if not isinstance(item, dict):
            raise ProviderUnavailableError
        return item

    def _call(
        self,
        creds: Credentials,
        method: str,
        path: str,
        body: Mapping[str, object] | None = None,
    ) -> dict[str, object]:
        key = creds.get("api_key")
        if not key:
            raise InvalidProviderCredentialsError
        request = urllib.request.Request(  # noqa: S310  # base URL is our own constant
            self._base_url + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as err:
            if err.code in (401, 403):
                raise InvalidProviderCredentialsError from None
            if err.code == 404 and "/instances/" in path:
                raise InstanceNotFoundError from None
            raise ProviderUnavailableError from None
        except (OSError, ValueError):
            raise ProviderUnavailableError from None
        if not isinstance(payload, dict):
            raise ProviderUnavailableError
        return payload


def _instance_path(instance_id: str) -> str:
    # Only digits go into the URL, so an id cannot reach another endpoint.
    if not (instance_id.isascii() and instance_id.isdigit()):
        raise InstanceNotFoundError
    return f"/api/v0/instances/{instance_id}"


def _to_instance(item: object) -> RemoteInstance:
    if not isinstance(item, dict) or item.get("id") is None:
        raise ProviderUnavailableError
    state = item.get("actual_status")
    status: InstanceStatus = (
        "starting" if state is None else _STATUS.get(str(state), "error")
    )
    ram = item.get("gpu_totalram")
    cost = item.get("dph_total")
    name = item.get("label")
    host = item.get("ssh_host")
    gpu = item.get("gpu_name")
    return RemoteInstance(
        instance_id=str(item["id"]),
        provider_id="vastai",
        name=name if isinstance(name, str) and name else str(item["id"]),
        gpu_name=gpu if isinstance(gpu, str) else None,
        vram_gb=ram / 1024 if isinstance(ram, int | float) else None,
        status=status,
        hourly_cost_usd=float(cost) if isinstance(cost, int | float) else None,
        ssh_host=host if isinstance(host, str) and host else None,
    )


def build_vastai_provider() -> MachineProvider:
    """The adapter the app factory registers."""
    return VastAiProvider()
