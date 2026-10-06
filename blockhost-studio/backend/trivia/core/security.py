from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import jwt
from pwdlib import PasswordHash

from backend.trivia.config import settings

ALGORITHM = "HS256"

_pwd_context = None


def _get_pwd_context() -> PasswordHash:
    global _pwd_context
    if _pwd_context is None:
        _pwd_context = PasswordHash.recommended()
    return _pwd_context


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    if hashed_password.startswith("$argon2"):
        try:
            return _get_pwd_context().verify(plain_password, hashed_password)
        except Exception:
            return False
    elif hashed_password.startswith("$2"):
        try:
            import bcrypt

            return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception:
            return False
    try:
        return _get_pwd_context().verify(plain_password, hashed_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    return _get_pwd_context().hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Issue a Blockhost-compatible access JWT (`sub` + `type: access`)."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(seconds=settings.JWT_ACCESS_TOKEN_EXPIRE_SECONDS)
    subject = str(to_encode.get("sub", ""))
    to_encode.update(
        {
            "sub": subject,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "jti": str(uuid.uuid4()),
        }
    )
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=ALGORITHM)
