"""P11.8c: the RunPod adapter against a local fake of the REST API v2."""

import json
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    OperationNotSupportedError,
    ProviderUnavailableError,
)
from app.lab.machines.providers.runpod import RunPodProvider, build_runpod_provider

KEY = "rp_secret_key"
CREDS = {"api_key": KEY}

Route = tuple[int, dict[str, str], object]


def pod(
    pod_id: str = "p1", status: str = "RUNNING", **extra: object
) -> dict[str, object]:
    base: dict[str, object] = {
        "id": pod_id,
        "name": "box",
        "status": status,
        "gpu": {"id": "NVIDIA GeForce RTX 4090", "count": 1},
        "cost": 0.44,
        "ssh": {
            "proxy": {"host": "ssh.runpod.io", "port": 22, "username": "p1-abc"},
            "direct": {"host": "203.0.113.9", "port": 40022, "username": "root"},
        },
    }
    return base | extra


class Server:
    def __init__(self, routes: dict[tuple[str, str], Route]) -> None:
        # seen: (method, path, Authorization header, body)
        self.seen: list[tuple[str, str, str | None, bytes]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length)
                outer.seen.append(
                    (self.command, self.path, self.headers.get("Authorization"), body)
                )
                status, headers, payload = routes.get(
                    (self.command, self.path), (404, {}, {"title": "Not Found"})
                )
                raw = (
                    payload
                    if isinstance(payload, bytes)
                    else json.dumps(payload).encode()
                )
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_GET = do_POST = _handle  # noqa: N815  # stdlib names

            def log_message(self, *args: object) -> None:
                return

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.http.server_address[1]}"


type Make = Callable[[dict[tuple[str, str], Route]], tuple[RunPodProvider, Server]]


@pytest.fixture
def make() -> Iterator[Make]:
    created: list[Server] = []

    def factory(routes: dict[tuple[str, str], Route]) -> tuple[RunPodProvider, Server]:
        server = Server(routes)
        created.append(server)
        return RunPodProvider(base_url=server.url), server

    yield factory
    for server in created:
        server.http.shutdown()
        server.http.server_close()


def test_metadata_given_runpod_declares_api_key_and_stop_start() -> None:
    meta = build_runpod_provider().metadata()
    assert (meta.id, meta.auth_fields, meta.supports_stop_start) == (
        "runpod",
        ("api_key",),
        True,
    )


def test_validate_credentials_given_good_key_returns_valid_with_email(
    make: Make,
) -> None:
    provider, server = make(
        {("GET", "/v2/account"): (200, {}, {"id": "u", "email": "a@b.c"})}
    )
    status = provider.validate_credentials(CREDS)
    assert status.is_valid and status.label == "a@b.c" and status.balance_usd is None
    assert server.seen[0][2] == f"Bearer {KEY}"


@pytest.mark.parametrize("code", [401, 403])
def test_validate_credentials_given_rejected_key_returns_invalid(
    make: Make, code: int
) -> None:
    provider, _ = make({("GET", "/v2/account"): (code, {}, {})})
    assert provider.validate_credentials(CREDS).is_valid is False


def test_validate_credentials_given_server_error_raises_unavailable(
    make: Make,
) -> None:
    provider, _ = make({("GET", "/v2/account"): (500, {}, {})})
    with pytest.raises(ProviderUnavailableError):
        provider.validate_credentials(CREDS)


@pytest.mark.parametrize("code", [404, 409])
def test_validate_credentials_given_instance_style_error_raises_unavailable(
    make: Make, code: int
) -> None:
    provider, _ = make({("GET", "/v2/account"): (code, {}, {})})
    with pytest.raises(ProviderUnavailableError):
        provider.validate_credentials(CREDS)


def test_list_instances_given_two_pages_maps_and_follows_cursor(make: Make) -> None:
    page1 = {
        "pods": [pod("p1")],
        "pagination": {"nextCursor": "c2", "hasNextPage": True},
    }
    page2 = {
        "pods": [pod("p2", "EXITED", gpu=None, cost=None)],
        "pagination": {"nextCursor": None, "hasNextPage": False},
    }
    provider, _ = make(
        {
            ("GET", "/v2/pods"): (200, {}, page1),
            ("GET", "/v2/pods?cursor=c2"): (200, {}, page2),
        }
    )
    first, second = provider.list_instances(CREDS)
    assert (first.instance_id, first.status, first.gpu_name, first.hourly_cost_usd) == (
        "p1",
        "running",
        "NVIDIA GeForce RTX 4090",
        0.44,
    )
    assert first.vram_gb is None and first.ssh_host == "203.0.113.9"
    assert (second.status, second.gpu_name, second.hourly_cost_usd) == (
        "stopped",
        None,
        None,
    )


@pytest.mark.parametrize(
    ("raw", "mapped"),
    [
        ("PROVISIONING", "starting"),
        ("STARTING", "starting"),
        ("RUNNING", "running"),
        ("EXITED", "stopped"),
        ("ERROR", "error"),
        ("WHATEVER", "error"),
    ],
)
def test_list_instances_given_pod_status_maps_it(
    make: Make, raw: str, mapped: str
) -> None:
    body = {"pods": [pod(status=raw)], "pagination": {"nextCursor": None}}
    provider, _ = make({("GET", "/v2/pods"): (200, {}, body)})
    assert provider.list_instances(CREDS)[0].status == mapped


def test_list_instances_given_wrong_key_raises_invalid_credentials(
    make: Make,
) -> None:
    provider, _ = make({("GET", "/v2/pods"): (401, {}, {})})
    with pytest.raises(InvalidProviderCredentialsError):
        provider.list_instances(CREDS)


def test_list_instances_given_bad_payload_raises_unavailable(make: Make) -> None:
    provider, _ = make({("GET", "/v2/pods"): (200, {}, b"not json")})
    with pytest.raises(ProviderUnavailableError):
        provider.list_instances(CREDS)


def test_list_instances_given_server_down_raises_unavailable() -> None:
    with pytest.raises(ProviderUnavailableError):
        RunPodProvider(base_url="http://127.0.0.1:1").list_instances(CREDS)


def test_request_given_redirect_does_not_follow_or_leak_key(make: Make) -> None:
    _, other_server = make({("GET", "/v2/pods"): (200, {}, {"pods": []})})
    provider, _ = make(
        {("GET", "/v2/pods"): (302, {"Location": other_server.url + "/v2/pods"}, {})}
    )
    with pytest.raises(ProviderUnavailableError):
        provider.list_instances(CREDS)
    assert other_server.seen == []


def test_start_instance_posts_start_action_and_returns_pod(make: Make) -> None:
    provider, server = make(
        {("POST", "/v2/pods/p1/action"): (200, {}, pod("p1", "STARTING"))}
    )
    instance = provider.start_instance(CREDS, "p1")
    assert instance.status == "starting"
    assert json.loads(server.seen[0][3]) == {"action": "start"}


def test_start_instance_given_unknown_pod_raises_not_found(make: Make) -> None:
    provider, _ = make({})
    with pytest.raises(InstanceNotFoundError):
        provider.start_instance(CREDS, "nope")


def test_stop_instance_posts_stop_action(make: Make) -> None:
    provider, server = make(
        {("POST", "/v2/pods/p1/action"): (200, {}, pod("p1", "EXITED"))}
    )
    provider.stop_instance(CREDS, "p1")
    assert json.loads(server.seen[0][3]) == {"action": "stop"}


def test_stop_instance_given_invalid_transition_raises_not_supported(
    make: Make,
) -> None:
    provider, _ = make({("POST", "/v2/pods/p1/action"): (409, {}, {})})
    with pytest.raises(OperationNotSupportedError):
        provider.stop_instance(CREDS, "p1")


def test_get_connection_info_given_running_prefers_direct_ssh(make: Make) -> None:
    provider, _ = make({("GET", "/v2/pods/p1"): (200, {}, pod("p1"))})
    info = provider.get_connection_info(CREDS, "p1")
    assert (info.kind, info.host, info.port, info.username) == (
        "ssh",
        "203.0.113.9",
        40022,
        "root",
    )


def test_get_connection_info_given_no_direct_falls_back_to_proxy(make: Make) -> None:
    ssh = {
        "proxy": {"host": "ssh.runpod.io", "port": 22, "username": "p1-abc"},
        "direct": None,
    }
    provider, _ = make({("GET", "/v2/pods/p1"): (200, {}, pod("p1", ssh=ssh))})
    assert provider.get_connection_info(CREDS, "p1").host == "ssh.runpod.io"


def test_get_connection_info_given_stopped_pod_has_no_host(make: Make) -> None:
    provider, _ = make({("GET", "/v2/pods/p1"): (200, {}, pod("p1", "EXITED"))})
    assert provider.get_connection_info(CREDS, "p1").host is None


def test_get_connection_info_given_unknown_pod_raises_not_found(make: Make) -> None:
    provider, _ = make({})
    with pytest.raises(InstanceNotFoundError):
        provider.get_connection_info(CREDS, "nope")


def test_errors_never_contain_the_key(make: Make) -> None:
    provider, _ = make({("GET", "/v2/pods"): (401, {}, {})})
    with pytest.raises(InvalidProviderCredentialsError) as excinfo:
        provider.list_instances(CREDS)
    assert KEY not in str(excinfo.value) and KEY not in repr(excinfo.value.args)


@pytest.mark.parametrize("bad_id", ["..", "../x", "a/b", "%2e%2e", "", "a b", "x" * 65])
def test_instance_id_that_is_not_plain_never_reaches_the_server(
    make: Make, bad_id: str
) -> None:
    provider, server = make({})

    with pytest.raises(InstanceNotFoundError):
        provider.start_instance(CREDS, bad_id)

    assert server.seen == []


def test_key_with_a_non_latin_character_is_reported_as_unavailable_not_a_crash(
    make: Make,
) -> None:
    provider, _ = make({})

    with pytest.raises(ProviderUnavailableError):
        provider.list_instances({"api_key": "key-€"})
