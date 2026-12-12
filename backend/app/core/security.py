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


# Verified against when the email is unknown, so a failed login takes the same time
# whether or not the account exists (no account enumeration by timing).
_DUMMY_HASH = _hasher.hash("timing-equaliser-not-a-real-password")


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def new_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hash). The raw value goes to the user only once."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


# Kept for readability at call sites.
new_reset_token = new_token
new_session_token = new_token


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
