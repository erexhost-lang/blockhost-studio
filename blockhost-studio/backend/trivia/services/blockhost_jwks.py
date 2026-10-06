"""Verify Blockhost-issued RS256 tokens via JWKS (cached), without sharing the
HS256 secret. Local-mode tokens (Studio-issued HS256) never touch this path."""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import httpx
from jose import JWTError, jwk, jwt

from backend.trivia.config import settings

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 300.0
_cache: dict[str, Any] = {"keys": None, "fetched_at": 0.0}


def _jwks_url() -> Optional[str]:
    explicit = (getattr(settings, "BLOCKHOST_JWKS_URL", None) or "").strip()
    if explicit:
        return explicit
    base = settings.blockhost_auth_base
    return f"{base}/api/.well-known/jwks.json" if base else None


def _fetch_jwks() -> Optional[list[dict]]:
    url = _jwks_url()
    if not url:
        return None
    now = time.monotonic()
    if _cache["keys"] is not None and now - _cache["fetched_at"] < _CACHE_TTL_SECONDS:
        return _cache["keys"]
    try:
        resp = httpx.get(url, timeout=3.0)
        resp.raise_for_status()
        keys = resp.json().get("keys") or []
    except Exception as e:
        logger.warning("Could not refresh Blockhost JWKS from %s: %s", url, e)
        # Serve stale keys rather than failing auth during a JWKS blip.
        return _cache["keys"]
    _cache["keys"] = keys or None
    _cache["fetched_at"] = now
    return _cache["keys"]


def verify_rs256_token(token: str) -> Optional[dict]:
    """Return claims for a Blockhost RS256 token, or None if not verifiable."""
    try:
        header = jwt.get_unverified_header(token)
    except JWTError:
        return None
    if header.get("alg") != "RS256":
        return None
    keys = _fetch_jwks()
    if not keys:
        return None
    kid = header.get("kid")
    for key in keys:
        if kid and key.get("kid") != kid:
            continue
        try:
            pub = jwk.construct(key, "RS256")
            return jwt.decode(token, pub, algorithms=["RS256"])
        except JWTError:
            continue
    return None
