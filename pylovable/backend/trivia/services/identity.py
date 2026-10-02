"""Unified identity: Blockhost is the account source of truth.

When BLOCKHOST_AUTH_URL (or BLOCKHOST_API_URL) is set, Blockhost Studio proxies auth
to Blockhost and mirrors the returned user into the local `users` table using
the same UUID so JWTs work across Blockhost Studio, Blockhost Cloud, and the Blockhost CLI.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.trivia.config import settings
from backend.trivia.db.models import Project, Session, User

logger = logging.getLogger(__name__)


class BlockhostAuthError(Exception):
    def __init__(self, status_code: int, detail: Any):
        self.status_code = status_code
        self.detail = detail
        super().__init__(str(detail))


def _auth_base() -> str:
    base = settings.blockhost_auth_base
    if not base:
        raise RuntimeError("BLOCKHOST_AUTH_URL is not configured")
    return base


async def blockhost_auth_request(
    method: str,
    path: str,
    *,
    json: dict | None = None,
    token: str | None = None,
    timeout: float = 3.0,
) -> dict[str, Any]:
    url = f"{_auth_base()}{path}"
    headers = {"User-Agent": "BlockhostStudio/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.request(method, url, json=json, headers=headers)
    except httpx.RequestError as exc:
        logger.error("Blockhost auth unreachable at %s: %s", url, exc)
        raise HTTPException(
            status_code=503,
            detail="Identity service unavailable. Try again shortly.",
        ) from exc

    try:
        data = resp.json() if resp.content else {}
    except Exception:
        data = {"detail": resp.text}

    if resp.status_code >= 400:
        detail = data.get("detail", data) if isinstance(data, dict) else data
        raise BlockhostAuthError(resp.status_code, detail)

    return data if isinstance(data, dict) else {"data": data}


def _display_name(bh_user: dict[str, Any]) -> str:
    return (
        bh_user.get("nickname")
        or bh_user.get("name")
        or (bh_user.get("email") or "").split("@")[0]
        or "user"
    )


async def upsert_local_user_from_blockhost(
    db: AsyncSession,
    bh_user: dict[str, Any],
    *,
    access_token: str | None = None,
) -> User:
    """Mirror a Blockhost user into the Studio local users table (same UUID)."""
    if not bh_user.get("id"):
        raise HTTPException(status_code=502, detail="Identity provider returned no user id")

    user_id = uuid.UUID(str(bh_user["id"]))
    email = str(bh_user.get("email", "")).lower().strip()
    name = _display_name(bh_user)
    email_verified = bool(bh_user.get("email_verified"))
    blockcoin = int(bh_user.get("blockcoin_balance") or 0)
    referrer = bh_user.get("referrer_code")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None and email:
        by_email = await db.execute(select(User).where(User.email == email))
        legacy = by_email.scalar_one_or_none()
        if legacy is not None and legacy.id != user_id:
            # Re-home Studio resources onto the canonical Blockhost user id.
            await db.execute(
                update(Project).where(Project.owner_id == legacy.id).values(owner_id=user_id)
            )
            await db.execute(
                update(Session).where(Session.user_id == legacy.id).values(user_id=user_id)
            )
            await db.delete(legacy)
            await db.flush()

    if user is None:
        user = User(
            id=user_id,
            email=email,
            name=name,
            hashed_password="",
            referrer_code=referrer,
            blockcoin_balance=blockcoin,
            email_verified_at=datetime.now(timezone.utc) if email_verified else None,
            is_active=True,
            plan="free",
            auth_provider="blockhost",
        )
        db.add(user)
    else:
        user.email = email or user.email
        user.name = name or user.name
        user.blockcoin_balance = blockcoin
        if referrer and not user.referrer_code:
            user.referrer_code = referrer
        if email_verified and user.email_verified_at is None:
            user.email_verified_at = datetime.now(timezone.utc)
        if not user.auth_provider or user.auth_provider == "local":
            user.auth_provider = "blockhost"

    await db.commit()
    await db.refresh(user)
    return user


async def fetch_blockhost_me(token: str) -> Optional[dict[str, Any]]:
    try:
        return await blockhost_auth_request("GET", "/api/auth/me", token=token)
    except (BlockhostAuthError, HTTPException):
        return None
