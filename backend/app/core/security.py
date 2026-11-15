"""Server-side password hashing with Argon2id."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_HASHER = PasswordHasher()


def hash_password(password: str) -> str:
    """Return a one-way, salted Argon2id hash that encodes its own parameters."""
    return _HASHER.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Return whether the password matches; False for a malformed stored hash."""
    try:
        return _HASHER.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        # Wrong password or malformed hash: a plain "no", no details, no logs.
        return False
