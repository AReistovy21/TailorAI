"""The rule that keeps the API address on the public internet and on HTTPS."""

import ipaddress
from urllib.parse import urlsplit


class ApiEndpointError(ValueError):
    """The base URL is not a public https address."""


def _is_internal(host: str) -> bool:
    if host.rstrip(".") == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    # Anything that is not a global unicast address: loopback, private, link-local,
    # unspecified, reserved, multicast.
    return not ip.is_global or ip.is_multicast


def validate_api_base_url(url: str) -> str:
    """Return the URL unchanged if it is https on a public host; no DNS lookup.

    shortcut: a host name that resolves to a private address (DNS rebinding) is not
    caught; upgrade when the URL can come from someone other than the key's owner.
    """
    try:
        parts = urlsplit(url)
        host = parts.hostname
        _ = parts.port  # raises on a junk or out-of-range port
    except ValueError as exc:
        raise ApiEndpointError("the API address is not valid") from exc
    if parts.scheme != "https" or not host or "@" in parts.netloc:
        raise ApiEndpointError("the API address must be https, without user info")
    if _is_internal(host):
        raise ApiEndpointError("the API address must be a public host")
    return url
