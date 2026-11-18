"""The single rule that keeps the OpenAI-compatible endpoint on this machine."""

import ipaddress
from urllib.parse import urlsplit

_SCHEMES = frozenset({"http", "https"})


class EndpointNotLocalError(ValueError):
    """The base URL does not point to a loopback address."""


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_local_base_url(url: str) -> str:
    """Return the URL unchanged if it is http(s) on a loopback host; no DNS lookup."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        _ = parts.port  # raises on a junk port
    except ValueError as exc:
        raise EndpointNotLocalError("the endpoint URL is not valid") from exc
    if parts.scheme not in _SCHEMES or host is None or not _is_loopback(host):
        raise EndpointNotLocalError("the endpoint must be http(s) on a loopback host")
    return url
