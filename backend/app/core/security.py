"""Password and token hashing helpers (spec §10.1).

Passwords use Argon2. Reset tokens are random, shown once to the user by email,
and only their SHA-256 hash is stored (spec §4.1).
"""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def new_reset_token() -> tuple[str, str]:
    """Return (raw_token_for_email, token_hash_for_database)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
