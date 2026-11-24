"""P1.6: the Hub token never leaves the Hub host, even through redirects."""

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.hf_connector.client import UrllibHubClient
from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError

TOKEN = "hf_secret_token"


class Server:
    def __init__(self, routes: dict[str, tuple[int, dict[str, str], bytes]]) -> None:
        self.seen: list[tuple[str, str | None]] = []  # (path, Authorization header)
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802  # stdlib name
                outer.seen.append((self.path, self.headers.get("Authorization")))
                status, headers, body = routes.get(self.path, (404, {}, b""))
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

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
def servers() -> Iterator[list[Server]]:
    created: list[Server] = []
    yield created
    for server in created:
        server.stop()


def _start(
    servers: list[Server], routes: dict[str, tuple[int, dict[str, str], bytes]]
) -> Server:
    server = Server(routes)
    servers.append(server)
    return server


FILE_PATH = "/org/name/resolve/main/model.gguf"


def test_open_file_given_a_direct_answer_sends_the_token_and_returns_the_bytes(
    servers: list[Server],
) -> None:
    hub = _start(servers, {FILE_PATH: (200, {}, b"weights")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with client.open_file("org/name", "model.gguf") as stream:
        assert stream.read() == b"weights"

    assert hub.seen == [(FILE_PATH, f"Bearer {TOKEN}")]


def test_open_file_given_a_redirect_to_another_host_drops_the_token(
    servers: list[Server],
) -> None:
    cdn = _start(servers, {"/blob": (200, {}, b"weights")})
    hub = _start(servers, {FILE_PATH: (302, {"Location": cdn.url + "/blob"}, b"")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with client.open_file("org/name", "model.gguf") as stream:
        assert stream.read() == b"weights"

    assert hub.seen == [(FILE_PATH, f"Bearer {TOKEN}")]
    assert cdn.seen == [("/blob", None)]  # a different port is a different origin


def test_open_file_given_a_redirect_to_the_same_host_keeps_the_token(
    servers: list[Server],
) -> None:
    hub = _start(
        servers,
        {
            FILE_PATH: (302, {"Location": "/moved"}, b""),
            "/moved": (200, {}, b"weights"),
        },
    )
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with client.open_file("org/name", "model.gguf") as stream:
        assert stream.read() == b"weights"

    assert hub.seen[1] == ("/moved", f"Bearer {TOKEN}")


def test_open_file_given_a_redirect_loop_gives_up(servers: list[Server]) -> None:
    hub = _start(servers, {FILE_PATH: (302, {"Location": FILE_PATH}, b"")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with pytest.raises(HubError):
        client.open_file("org/name", "model.gguf")

    assert len(hub.seen) <= 6


@pytest.mark.parametrize("location", ["file:///etc/passwd", "ftp://example.com/x"])
def test_open_file_given_a_redirect_to_a_non_http_scheme_refuses(
    servers: list[Server], location: str
) -> None:
    hub = _start(servers, {FILE_PATH: (302, {"Location": location}, b"")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with pytest.raises(HubError):
        client.open_file("org/name", "model.gguf")


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (404, ModelNotFoundError),
        (401, HubAccessError),
        (403, HubAccessError),
        (500, HubError),
    ],
)
def test_open_file_given_an_error_status_raises_the_matching_hub_error(
    servers: list[Server], status: int, error: type[Exception]
) -> None:
    hub = _start(servers, {FILE_PATH: (status, {}, b"nope")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    with pytest.raises(error) as caught:
        client.open_file("org/name", "model.gguf")

    assert TOKEN not in str(caught.value)


JSON_PATH = "/org/name/resolve/main/config.json"


def test_get_json_file_given_a_redirect_to_another_host_drops_the_token(
    servers: list[Server],
) -> None:
    cdn = _start(servers, {"/blob": (200, {}, b'{"a": 1}')})
    hub = _start(servers, {JSON_PATH: (302, {"Location": cdn.url + "/blob"}, b"")})
    client = UrllibHubClient(TOKEN, base_url=hub.url)

    assert client.get_json_file("org/name", "config.json") == {"a": 1}

    assert hub.seen == [(JSON_PATH, f"Bearer {TOKEN}")]
    assert cdn.seen == [("/blob", None)]


def test_model_info_given_a_redirect_to_another_host_drops_the_token(
    servers: list[Server],
) -> None:
    cdn = _start(servers, {"/info": (200, {}, b"{}")})
    info_path = "/api/models/org/name?blobs=true"
    hub = _start(servers, {info_path: (302, {"Location": cdn.url + "/info"}, b"")})

    UrllibHubClient(TOKEN, base_url=hub.url).model_info("org/name")

    assert cdn.seen == [("/info", None)]


def test_token_is_valid_given_a_refusal_says_false_and_a_success_true(
    servers: list[Server],
) -> None:
    good = _start(servers, {"/api/whoami-v2": (200, {}, b"{}")})
    bad = _start(servers, {"/api/whoami-v2": (401, {}, b"")})

    assert UrllibHubClient(TOKEN, base_url=good.url).token_is_valid()
    assert not UrllibHubClient(TOKEN, base_url=bad.url).token_is_valid()


def test_get_json_file_given_a_missing_file_returns_none(
    servers: list[Server],
) -> None:
    hub = _start(servers, {})

    assert (
        UrllibHubClient(TOKEN, base_url=hub.url).get_json_file("a/b", "x.json") is None
    )
