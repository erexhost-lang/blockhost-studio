"""Short-lived signed preview tokens.

The dashboard (its own origin) mints one per project via an owner-only endpoint
and appends it to the preview iframe URL (?pt=...). The preview app — served
from a dedicated origin so generated apps never share one with the dashboard —
validates signature, expiry and project binding, then stamps an HttpOnly cookie
scoped to /preview/{project_id} so the generated app's own subresource requests
(assets, fetch, HMR websocket) authenticate without any token visible to page
JavaScript.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from jose import JWTError, jwt

from backend.trivia.config import settings

_ALGORITHM = "HS256"


def _signing_secret() -> str:
    secret = settings.jwt_secret
    if not secret:
        raise RuntimeError("JWT secret not configured; cannot sign preview tokens")
    return secret


def create_preview_token(project_id: UUID, user_id: UUID, ttl_seconds: Optional[int] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(seconds=ttl_seconds or settings.PREVIEW_TOKEN_EXPIRE_SECONDS)
    return jwt.encode(
        {
            "sub": str(user_id),
            "project": str(project_id),
            "type": "preview",
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
        },
        _signing_secret(),
        algorithm=_ALGORITHM,
    )


def verify_preview_token(token: str, project_id: UUID) -> bool:
    try:
        payload = jwt.decode(token, _signing_secret(), algorithms=[_ALGORITHM])
    except JWTError:
        return False
    if payload.get("type") != "preview":
        return False
    if payload.get("project") != str(project_id):
        return False
    return True


def preview_cookie_name(project_id: UUID) -> str:
    return f"pv_{UUID(str(project_id)).hex}"
