"""RFC 6238 TOTP (Time-based One-Time Password) helpers using stdlib only."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def generate_totp_secret() -> str:
    """Return a 160-bit Base32-encoded TOTP secret without padding."""
    raw = secrets.token_bytes(20)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def build_otpauth_uri(secret: str, email: str, issuer: str = "TailorAI Suite") -> str:
    """Build an otpauth:// URI compatible with standard authenticator apps."""
    label = quote(f"{issuer}:{email}")
    issuer_param = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer_param}&digits=6&period=30"


def generate_totp_code(
    secret: str, for_time: int | None = None, period: int = 30
) -> str:
    """Compute the 6-digit TOTP code for `for_time` (defaults to current UTC)."""
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((for_time if for_time is not None else time.time()) // period)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (
        struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    ) % 1_000_000
    return f"{code_int:06d}"


def verify_totp_code(
    secret: str, code: str, *, window: int = 1, now: int | None = None, period: int = 30
) -> bool:
    """Verify a 6-digit TOTP code within `[-window, +window]` time steps."""
    cleaned = code.strip()
    if len(cleaned) != 6 or not cleaned.isdigit():
        return False
    base_time = int(now if now is not None else time.time())
    for step in range(-window, window + 1):
        candidate = generate_totp_code(
            secret, for_time=base_time + step * period, period=period
        )
        if hmac.compare_digest(cleaned, candidate):
            return True
    return False
