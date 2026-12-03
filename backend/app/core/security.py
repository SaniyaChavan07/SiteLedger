"""
Password hashing (Argon2 via pwdlib) and JWT helpers.

Rules enforced here:
- Passwords are never stored or returned in plain text.
- JWT subject is always the user's integer ID (str-encoded).
- Role is NOT embedded in the token; it is always re-read from the DB.
- Secret key is loaded from settings; no hardcoded fallback.
"""

from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

# ── Password hashing ──────────────────────────────────────────────────────────

_pwd = PasswordHash((Argon2Hasher(),))


def hash_password(plain: str) -> str:
    return _pwd.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(user_id: int) -> tuple[str, datetime]:
    """Return (encoded_jwt, expiry_datetime_utc)."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "iat": now, "exp": expire}
    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return token, expire


def decode_access_token(token: str) -> int:
    """
    Validate signature and expiry; return the user_id (int).
    Raises jwt.PyJWTError on any failure — callers convert to HTTP 401.
    """
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    sub = payload.get("sub")
    if sub is None:
        raise jwt.InvalidTokenError("Missing subject claim")
    return int(sub)
