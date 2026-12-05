"""Asks a provider whether a key works: GET <baseUrl>/models, no redirects.

The name is resolved here, every address must be public, and the connection goes to
the address that was checked (the name stays only for Host and TLS), so the key cannot
be sent to a private host by a second DNS answer. Nothing logs or returns the key or
the response body.
"""

import http.client
import ipaddress
import socket
import ssl
from collections.abc import Callable
from typing import Protocol
from urllib.parse import urlsplit

from app.lab.engines.adapters.api_chat.endpoint import (
    ApiEndpointError,
    is_public_ip,
    validate_api_base_url,
)

TIMEOUT_S = 10.0

Connect = Callable[[str, str, int | None], http.client.HTTPSConnection]
Resolve = Callable[[str, int | None], list[str]]


class Probe(Protocol):
    def __call__(self, driver: str, base_url: str, api_key: str) -> str:
        """ "authenticated", "not_authenticated" or "not_found"."""
        ...


class _PinnedConnection(http.client.HTTPSConnection):
    """Connects to `ip`; Host header and TLS name check use the host name."""

    def __init__(self, host: str, ip: str, port: int | None) -> None:
        super().__init__(host, port, timeout=TIMEOUT_S)
        self._ip = ip
        self._tls = ssl.create_default_context()

    def connect(self) -> None:
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._tls.wrap_socket(sock, server_hostname=self.host)


def _connect(host: str, ip: str, port: int | None) -> http.client.HTTPSConnection:
    return _PinnedConnection(host, ip, port)


def _resolve(host: str, port: int | None) -> list[str]:
    infos = socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


def _all_public(ips: list[str]) -> bool:
    try:
        return bool(ips) and all(is_public_ip(ipaddress.ip_address(i)) for i in ips)
    except ValueError:
        return False


def _headers(driver: str, api_key: str) -> dict[str, str]:
    if driver == "anthropic":
        return {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
    return {"Authorization": f"Bearer {api_key}"}


class HttpProbe:
    def __init__(
        self, connect: Connect = _connect, resolve: Resolve = _resolve
    ) -> None:
        self._connect = connect  # swapped by tests at the HTTP boundary
        self._resolve = resolve

    def __call__(self, driver: str, base_url: str, api_key: str) -> str:
        try:
            validate_api_base_url(base_url)
            parts = urlsplit(base_url.rstrip("/"))
            host = parts.hostname or ""
            ips = self._resolve(host, parts.port)
            if not _all_public(ips):
                return "not_found"
            conn = self._connect(host, ips[0], parts.port)
        except (ApiEndpointError, OSError, ValueError):
            return "not_found"
        try:
            # http.client never follows redirects: a 3xx falls to "not_found".
            conn.request(
                "GET", parts.path + "/models", headers=_headers(driver, api_key)
            )
            status = conn.getresponse().status
        except (OSError, ValueError, http.client.HTTPException):
            return "not_found"  # no detail: the cause may hold a header value
        finally:
            conn.close()
        if 200 <= status < 300:
            return "authenticated"
        return "not_authenticated" if status in (401, 403) else "not_found"
