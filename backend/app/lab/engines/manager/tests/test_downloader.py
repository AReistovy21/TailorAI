"""P1.11: UrllibDownloader refuses untrusted hosts, redirects and oversized files."""

import io
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from app.lab.engines.manager import downloader
from app.lab.engines.manager.downloader import (
    UrllibDownloader,
    _TrustedRedirects,
    check_download_url,
)
from app.lab.engines.manager.errors import DownloadRefusedError

GOOD = "https://github.com/ggml-org/llama.cpp/releases/download/b1/llama.zip"


class _Response(io.BytesIO):
    def __init__(self, data: bytes, length: str | None = None) -> None:
        super().__init__(data)
        self.headers = {} if length is None else {"Content-Length": length}


class _Opener:
    def __init__(self, respond: Callable[[], _Response]) -> None:
        self._respond = respond

    @contextmanager
    def open(self, url: str, timeout: float) -> Iterator[_Response]:
        yield self._respond()


def _use(monkeypatch: pytest.MonkeyPatch, respond: Callable[[], _Response]) -> None:
    monkeypatch.setattr(
        urllib.request, "build_opener", lambda *handlers: _Opener(respond)
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b/releases/download/x/f.zip",
        "https://evil.example.com/f.zip",
        "https://github.com.evil.example.com/f.zip",
        "file:///etc/passwd",
        "ftp://github.com/f.zip",
    ],
)
def test_check_download_url_given_an_untrusted_url_raises(url: str) -> None:
    with pytest.raises(DownloadRefusedError):
        check_download_url(url)


@pytest.mark.parametrize(
    "host",
    [
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    ],
)
def test_check_download_url_given_a_trusted_https_host_passes(host: str) -> None:
    check_download_url(f"https://{host}/x")


def test_redirect_given_a_target_off_the_trusted_hosts_raises() -> None:
    handler = _TrustedRedirects()
    request = urllib.request.Request(GOOD)

    with pytest.raises(DownloadRefusedError):
        handler.redirect_request(  # type: ignore[no-untyped-call]  # stdlib hook is untyped
            request, io.BytesIO(), 302, "Found", {}, "https://evil.example.com/f"
        )


def test_redirect_given_a_trusted_target_is_followed() -> None:
    handler = _TrustedRedirects()
    request = urllib.request.Request(GOOD)

    follow = handler.redirect_request(  # type: ignore[no-untyped-call]  # stdlib hook is untyped
        request,
        io.BytesIO(),
        302,
        "Found",
        {},
        "https://objects.githubusercontent.com/f",
    )

    assert follow is not None
    assert follow.full_url == "https://objects.githubusercontent.com/f"


def test_fetch_given_an_untrusted_url_raises_before_any_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*handlers: object) -> None:
        raise AssertionError("no request may be made")

    monkeypatch.setattr(urllib.request, "build_opener", boom)

    with pytest.raises(DownloadRefusedError):
        UrllibDownloader().fetch("https://evil.example.com/f", tmp_path / "f", 10)


def test_fetch_writes_the_body_to_the_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, lambda: _Response(b"abc", "3"))
    dest = tmp_path / "f"

    UrllibDownloader().fetch(GOOD, dest, 10)

    assert dest.read_bytes() == b"abc"


def test_fetch_given_a_content_length_over_the_limit_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, lambda: _Response(b"abc", "999"))

    with pytest.raises(DownloadRefusedError):
        UrllibDownloader().fetch(GOOD, tmp_path / "f", 10)


def test_fetch_given_a_body_over_the_limit_without_length_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, lambda: _Response(b"x" * 50))

    with pytest.raises(DownloadRefusedError):
        UrllibDownloader().fetch(GOOD, tmp_path / "f", 10)


def test_fetch_given_a_cancel_raises_and_stops_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, lambda: _Response(b"x" * 50))

    with pytest.raises(DownloadRefusedError):
        UrllibDownloader().fetch(GOOD, tmp_path / "f", 1000, lambda: True)


def test_fetch_given_a_network_error_raises_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> _Response:
        raise urllib.error.URLError("down")

    _use(monkeypatch, fail)

    with pytest.raises(DownloadRefusedError):
        UrllibDownloader().fetch(GOOD, tmp_path / "f", 10)


def test_the_module_keeps_a_download_limit() -> None:
    assert downloader.MAX_DOWNLOAD_BYTES > 0
