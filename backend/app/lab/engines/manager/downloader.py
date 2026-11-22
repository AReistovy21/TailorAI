"""Download a release file from GitHub, and only from GitHub."""

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from app.lab.engines.manager.errors import DownloadRefusedError

TRUSTED_HOSTS = frozenset(
    {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }
)
MAX_DOWNLOAD_BYTES = 8 * 1024**3
_CHUNK = 1024 * 1024
_TIMEOUT_SECONDS = 60


class Downloader(Protocol):
    def fetch(
        self,
        url: str,
        dest: Path,
        max_bytes: int,
        should_stop: Callable[[], bool],
    ) -> None: ...


def check_download_url(url: str) -> None:
    """https only, and only the hosts GitHub serves releases from."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in TRUSTED_HOSTS:
        raise DownloadRefusedError


class _TrustedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(  # type: ignore[no-untyped-def]  # signature of the stdlib hook
        self, req, fp, code, msg, headers, newurl
    ):
        check_download_url(newurl)  # a redirect may not leave the trusted hosts
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class UrllibDownloader:
    def fetch(
        self,
        url: str,
        dest: Path,
        max_bytes: int = MAX_DOWNLOAD_BYTES,
        should_stop: Callable[[], bool] = lambda: False,
    ) -> None:
        check_download_url(url)
        opener = urllib.request.build_opener(_TrustedRedirects)
        try:
            with opener.open(url, timeout=_TIMEOUT_SECONDS) as response:  # noqa: S310  # https, host checked
                length = response.headers.get("Content-Length")
                if length and length.isdigit() and int(length) > max_bytes:
                    raise DownloadRefusedError
                written = 0
                with dest.open("wb") as out:
                    while chunk := response.read(_CHUNK):
                        if should_stop():
                            raise DownloadRefusedError  # a cancelled job stops here
                        written += len(chunk)
                        if written > max_bytes:
                            raise DownloadRefusedError
                        out.write(chunk)
        except (urllib.error.URLError, OSError, TimeoutError):
            raise DownloadRefusedError from None
