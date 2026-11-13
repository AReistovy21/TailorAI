"""Password Hasher: the only place the server turns a password into a stored hash or checks one.

Used in-process by the Auth/Session controller (login), Signup controller, Servizio Inviti
(invite acceptance) and create-admin. The plaintext is never stored, logged, or put in an error.
"""

from werkzeug.security import check_password_hash, generate_password_hash

METHOD = "scrypt"


def hash_password(password: str) -> str:
    """Return a salted scrypt hash ("scrypt:n:r:p$salt$hash") safe to store."""
    if not password:
        raise ValueError("password must not be empty")
    return generate_password_hash(password, method=METHOD)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """True only when `password` matches a scrypt `stored_hash`; anything else is False."""
    # Only accept hashes this module produced, so a plaintext or weaker hash in the DB never verifies.
    if not stored_hash or not stored_hash.startswith(METHOD + ":"):
        return False
    return check_password_hash(stored_hash, password)
