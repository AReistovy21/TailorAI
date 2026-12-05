"""The rule that keeps the API address on the public internet and on HTTPS."""

import ipaddress
from urllib.parse import urlsplit


class ApiEndpointError(ValueError):
    """The base URL is not a public https address."""


_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_LOCAL_NAMES = frozenset({"localhost", "localhost.localdomain"})


def is_public_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address):
        # IPv4 hidden in an IPv6 address: judge the embedded IPv4 address.
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif int(ip) < 2**32 or ip in _NAT64:  # ::/96 (compatible) and NAT64
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    # Anything that is not a global unicast address: loopback, private, link-local,
    # unspecified, reserved, multicast.
    return ip.is_global and not ip.is_multicast


def _is_internal(host: str) -> bool:
    # The socket layer folds fullwidth forms into ASCII (IDNA): refuse them.
    if not host.isascii():
        return True
    name = host.removesuffix(".")
    if not name:
        return True
    if ":" in name:
        try:
            return not is_public_ip(ipaddress.ip_address(name))
        except ValueError:
            return True
    last = name.rsplit(".", 1)[-1]
    if last.isdigit() or last.startswith("0x"):
        # An IPv4 literal, maybe in a short, hex or octal form the resolver accepts:
        # only plain dotted decimal that ipaddress parses is allowed.
        try:
            return not is_public_ip(ipaddress.ip_address(name))
        except ValueError:
            return True
    return name in _LOCAL_NAMES or name.endswith(".localhost")


def validate_api_base_url(url: str) -> str:
    """Return the URL unchanged if it is https on a public host; no DNS lookup.

    shortcut: a host name that resolves to a private address (DNS rebinding) is not
    caught; upgrade when the URL can come from someone other than the key's owner.
    """
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port  # raises on a junk or out-of-range port
    except ValueError as exc:
        raise ApiEndpointError("the API address is not valid") from exc
    if parts.scheme != "https" or not host or "@" in parts.netloc or port == 0:
        raise ApiEndpointError("the API address must be https, without user info")
    if _is_internal(host):
        raise ApiEndpointError("the API address must be a public host")
    return url
