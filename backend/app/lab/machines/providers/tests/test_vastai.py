"""P11.8d: the Vast.ai adapter against a local fake server (no internet, no money)."""

import json
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    ProviderUnavailableError,
)
from app.lab.machines.providers.vastai import VastAiProvider, build_vastai_provider

KEY = "vast_secret_key"
CREDS = {"api_key": KEY}

Reply = tuple[int, dict[str, object], dict[str, str]]  # status, json body, headers


class Server:
    def __init__(self) -> None:
        # (method, path without query) -> reply; changed by each test
        self.routes: dict[tuple[str, str], Reply | Callable[[str, bytes], Reply]] = {}
        self.seen: list[tuple[str, str, str | None, bytes]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length)
                outer.seen.append(
                    (self.command, self.path, self.headers.get("Authorization"), body)
                )
                route = outer.routes.get((self.command, self.path.split("?")[0]))
                if route is None:
                    route = (404, {}, {})
                elif callable(route):
                    route = route(self.path, body)
                status, payload, headers = route
                data = json.dumps(payload).encode()
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_PUT = _serve  # noqa: N815  # stdlib names

            def log_message(self, *args: object) -> None:
                return

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.http.server_address[1]}"

    def stop(self) -> None:
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def server() -> Iterator[Server]:
    fake = Server()
    yield fake
    fake.stop()


@pytest.fixture
def provider(server: Server) -> VastAiProvider:
    return VastAiProvider(base_url=server.url)


def _instance(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": 42,
        "label": "lab",
        "actual_status": "running",
        "intended_status": "running",
        "gpu_name": "RTX 4090",
        "gpu_totalram": 24564,
        "num_gpus": 1,
        "dph_total": 0.35,
        "ssh_host": "ssh7.vast.ai",
        "ssh_port": 10600,
    }
    return base | over


def test_metadata(provider: VastAiProvider) -> None:
    meta = provider.metadata()
    assert (meta.id, meta.auth_fields, meta.supports_stop_start) == (
        "vastai",
        ("api_key",),
        True,
    )


def test_validate_credentials_ok(server: Server, provider: VastAiProvider) -> None:
    server.routes[("GET", "/api/v0/users/current")] = (
        200,
        {"email": "a@b.c", "balance": 12.5},
        {},
    )
    status = provider.validate_credentials(CREDS)
    assert (status.is_valid, status.label, status.balance_usd) == (True, "a@b.c", 12.5)
    assert server.seen[0][2] == f"Bearer {KEY}"


@pytest.mark.parametrize("code", [401, 403])
def test_validate_credentials_wrong_key(
    server: Server, provider: VastAiProvider, code: int
) -> None:
    server.routes[("GET", "/api/v0/users/current")] = (code, {}, {})
    assert provider.validate_credentials(CREDS).is_valid is False


def test_list_instances_maps_and_follows_pages(
    server: Server, provider: VastAiProvider
) -> None:
    def page(path: str, _: bytes) -> Reply:
        if "after_token=t2" in path:
            return 200, {"instances": [_instance(id=2, actual_status="exited")]}, {}
        return (
            200,
            {
                "instances": [
                    _instance(),
                    _instance(id=3, actual_status=None, intended_status="running"),
                    _instance(id=4, actual_status="weird", gpu_name=None),
                ],
                "next_token": "t2",
            },
            {},
        )

    server.routes[("GET", "/api/v1/instances")] = page
    got = provider.list_instances(CREDS)
    assert [i.instance_id for i in got] == ["42", "3", "4", "2"]
    first = got[0]
    assert (first.provider_id, first.name, first.gpu_name) == (
        "vastai",
        "lab",
        "RTX 4090",
    )
    assert first.vram_gb == pytest.approx(24564 / 1024)
    assert (first.hourly_cost_usd, first.ssh_host) == (0.35, "ssh7.vast.ai")
    assert [i.status for i in got] == ["running", "starting", "error", "stopped"]


def test_missing_costs_are_none(server: Server, provider: VastAiProvider) -> None:
    server.routes[("GET", "/api/v1/instances")] = (
        200,
        {"instances": [{"id": 9, "actual_status": "running"}]},
        {},
    )
    item = provider.list_instances(CREDS)[0]
    assert (item.gpu_name, item.vram_gb, item.hourly_cost_usd) == (None, None, None)


def test_list_wrong_key(server: Server, provider: VastAiProvider) -> None:
    server.routes[("GET", "/api/v1/instances")] = (401, {}, {})
    with pytest.raises(InvalidProviderCredentialsError):
        provider.list_instances(CREDS)


@pytest.mark.parametrize("reply", [(500, {}, {}), (200, {"nope": 1}, {})])
def test_5xx_and_bad_payload_are_unavailable(
    server: Server, provider: VastAiProvider, reply: Reply
) -> None:
    server.routes[("GET", "/api/v1/instances")] = reply
    with pytest.raises(ProviderUnavailableError) as err:
        provider.list_instances(CREDS)
    assert KEY not in str(err.value)


def test_unreachable_is_unavailable() -> None:
    with pytest.raises(ProviderUnavailableError):
        VastAiProvider(base_url="http://127.0.0.1:1").list_instances(CREDS)


def test_redirect_is_not_followed_and_key_not_leaked(
    server: Server, provider: VastAiProvider
) -> None:
    other = Server()
    server.routes[("GET", "/api/v1/instances")] = (
        302,
        {},
        {"Location": other.url + "/steal"},
    )
    with pytest.raises(ProviderUnavailableError):
        provider.list_instances(CREDS)
    assert other.seen == []
    other.stop()


def test_start_instance_puts_running_then_reads_it(
    server: Server, provider: VastAiProvider
) -> None:
    server.routes[("PUT", "/api/v0/instances/42")] = (200, {"success": True}, {})
    server.routes[("GET", "/api/v0/instances/42")] = (
        200,
        {"instances": _instance(actual_status="loading")},
        {},
    )
    got = provider.start_instance(CREDS, "42")
    assert got.status == "starting"
    method, _, auth, body = server.seen[0]
    assert (method, auth, json.loads(body)) == (
        "PUT",
        f"Bearer {KEY}",
        {"state": "running"},
    )


def test_stop_instance_puts_stopped(server: Server, provider: VastAiProvider) -> None:
    server.routes[("PUT", "/api/v0/instances/42")] = (200, {"success": True}, {})
    provider.stop_instance(CREDS, "42")
    assert json.loads(server.seen[0][3]) == {"state": "stopped"}


def test_unknown_instance(provider: VastAiProvider) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.stop_instance(CREDS, "7")
    with pytest.raises(InstanceNotFoundError):
        provider.get_connection_info(CREDS, "7")


def test_non_numeric_id_is_not_found(provider: VastAiProvider) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.stop_instance(CREDS, "../users")


def test_connection_info_running_and_not_running(
    server: Server, provider: VastAiProvider
) -> None:
    server.routes[("GET", "/api/v0/instances/42")] = (
        200,
        {"instances": _instance()},
        {},
    )
    info = provider.get_connection_info(CREDS, "42")
    assert (info.kind, info.host, info.port, info.username) == (
        "ssh",
        "ssh7.vast.ai",
        10600,
        "root",
    )
    server.routes[("GET", "/api/v0/instances/42")] = (
        200,
        {"instances": _instance(actual_status="exited")},
        {},
    )
    assert provider.get_connection_info(CREDS, "42").host is None


def test_missing_api_key_is_invalid(provider: VastAiProvider) -> None:
    with pytest.raises(InvalidProviderCredentialsError):
        provider.list_instances({})


def test_build_returns_adapter() -> None:
    assert build_vastai_provider().metadata().id == "vastai"


def test_unicode_digits_in_an_id_are_not_found(provider: VastAiProvider) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.stop_instance(CREDS, "٣٤")  # Arabic-Indic digits
