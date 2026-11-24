"""RunPod adapter (D9): REST API v2, `https://api.runpod.io/v2`, Bearer API key."""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import cast

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    OperationNotSupportedError,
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

DEFAULT_BASE_URL = "https://api.runpod.io"
TIMEOUT_SECONDS = 20
MAX_PAGES = 50  # a bound so a misbehaving cursor cannot loop forever

_STATUS: dict[str, InstanceStatus] = {
    "PROVISIONING": "starting",
    "STARTING": "starting",
    "RUNNING": "running",
    "EXITED": "stopped",
    "ERROR": "error",
}

type Json = dict[str, object]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: the key goes only to the provider's own origin."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class RunPodProvider:
    """Stateless RunPod client; the API key arrives in `creds` on every call."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL) -> None:
        self._base_url = base_url.rstrip("/")

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata("runpod", "Runpod", ("api_key",), True)

    def validate_credentials(self, creds: Credentials) -> ProviderAccountStatus:
        try:
            account = self._request("GET", "/v2/account", creds)
        except InvalidProviderCredentialsError:
            return ProviderAccountStatus(is_valid=False)
        except (InstanceNotFoundError, OperationNotSupportedError):
            raise ProviderUnavailableError() from None  # not an instance error here
        email = account.get("email")
        return ProviderAccountStatus(
            is_valid=True, label=email if isinstance(email, str) else None
        )

    def list_instances(self, creds: Credentials) -> list[RemoteInstance]:
        instances: list[RemoteInstance] = []
        path = "/v2/pods"
        for _ in range(MAX_PAGES):
            page = self._request("GET", path, creds)
            pods = page.get("pods")
            if not isinstance(pods, list):
                raise ProviderUnavailableError()
            instances.extend(_to_instance(_as_json(item)) for item in pods)
            pagination = page.get("pagination")
            cursor = (
                pagination.get("nextCursor") if isinstance(pagination, dict) else None
            )
            if not isinstance(cursor, str):
                break
            path = f"/v2/pods?cursor={urllib.parse.quote(cursor)}"
        return instances

    def start_instance(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        return _to_instance(self._action(creds, instance_id, "start"))

    def stop_instance(self, creds: Credentials, instance_id: str) -> None:
        self._action(creds, instance_id, "stop")

    def get_connection_info(
        self, creds: Credentials, instance_id: str
    ) -> ConnectionInfo:
        pod = self._request("GET", _pod_path(instance_id), creds)
        if _status(pod) != "running":
            return ConnectionInfo(kind="ssh")
        ssh = pod.get("ssh")
        if not isinstance(ssh, dict):
            return ConnectionInfo(kind="ssh")
        # direct supports scp/rsync; the proxy is the fallback
        endpoint = ssh.get("direct") or ssh.get("proxy")
        if not isinstance(endpoint, dict):
            return ConnectionInfo(kind="ssh")
        host, port, user = (endpoint.get(k) for k in ("host", "port", "username"))
        return ConnectionInfo(
            kind="ssh",
            host=host if isinstance(host, str) else None,
            port=port if isinstance(port, int) else None,
            username=user if isinstance(user, str) else None,
        )

    def _action(self, creds: Credentials, instance_id: str, action: str) -> Json:
        return self._request(
            "POST", _pod_path(instance_id) + "/action", creds, {"action": action}
        )

    def _request(
        self,
        method: str,
        path: str,
        creds: Credentials,
        body: Json | None = None,
    ) -> Json:
        headers = {"Authorization": f"Bearer {creds.get('api_key', '')}"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(  # noqa: S310  # fixed https base URL
            self._base_url + path, data=data, headers=headers, method=method
        )
        try:
            with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                raw: bytes = response.read()
        except urllib.error.HTTPError as error:
            raise _map_http_error(error.code) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise ProviderUnavailableError() from None
        if not raw:
            return {}  # terminate-style calls answer 204 with no body
        try:
            return _as_json(json.loads(raw))
        except (ValueError, ProviderUnavailableError):
            raise ProviderUnavailableError() from None


def _map_http_error(code: int) -> Exception:
    if code in (401, 403):
        return InvalidProviderCredentialsError()
    if code == 404:
        return InstanceNotFoundError()
    if code == 409:
        return OperationNotSupportedError()
    return ProviderUnavailableError()


def _pod_path(instance_id: str) -> str:
    # Plain ids only, so dots or slashes cannot walk to another endpoint.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", instance_id):
        raise InstanceNotFoundError()
    return f"/v2/pods/{instance_id}"


def _as_json(value: object) -> Json:
    if not isinstance(value, dict):
        raise ProviderUnavailableError()
    return cast(Json, value)


def _status(pod: Json) -> InstanceStatus:
    raw = pod.get("status")
    return _STATUS.get(raw, "error") if isinstance(raw, str) else "error"


def _to_instance(pod: Json) -> RemoteInstance:
    pod_id, name, gpu, cost = (pod.get(k) for k in ("id", "name", "gpu", "cost"))
    if not isinstance(pod_id, str):
        raise ProviderUnavailableError()
    gpu_name = gpu.get("id") if isinstance(gpu, dict) else None
    ssh = pod.get("ssh")
    endpoint = (
        (ssh.get("direct") or ssh.get("proxy")) if isinstance(ssh, dict) else None
    )
    host = endpoint.get("host") if isinstance(endpoint, dict) else None
    running = _status(pod) == "running"
    return RemoteInstance(
        instance_id=pod_id,
        provider_id="runpod",
        name=name if isinstance(name, str) else pod_id,
        gpu_name=gpu_name if isinstance(gpu_name, str) else None,
        vram_gb=None,  # the Pods API does not report VRAM
        status=_status(pod),
        hourly_cost_usd=float(cost) if isinstance(cost, int | float) else None,
        ssh_host=host if running and isinstance(host, str) else None,
    )


def build_runpod_provider() -> MachineProvider:
    """Build the adapter for the app factory."""
    return RunPodProvider()
