"""Shared fixed-window rate limiter: Redis-backed, in-process fallback.

Same trust model as Blockhost's services/rate_limit.py — Redis keeps the
counter, a broken Redis degrades to per-process counting (single worker dev),
and 429s are raised as HTTPException for direct use as a route dependency.
"""

from __future__ import annotations

import logging
import time
from collections import deque

from fastapi import HTTPException

from backend.trivia.config import settings
from backend.trivia.services.runtime_limits import get_redis

logger = logging.getLogger(__name__)

_local_buckets: dict[str, deque[float]] = {}
_local_cooldowns: dict[str, float] = {}
_DISABLED_UNTIL = 0.0


def get_client_ip(request) -> str:
    """Client IP for rate-limit keys.

    X-Forwarded-For is honored ONLY when the direct peer is a trusted proxy
    (the Caddy edge), and then only its rightmost entry — the address our own
    proxy saw. A caller connecting directly can send arbitrary XFF values, so
    trusting them would let an attacker rotate fake IPs past every per-IP
    limit.
    """
    if request is None:
        return "unknown"
    client = getattr(request, "client", None)
    peer = client.host if client else "unknown"
    xff = request.headers.get("x-forwarded-for")
    if xff:
        trusted = {p.strip() for p in settings.TRUSTED_PROXY_IPS.split(",") if p.strip()}
        if peer in trusted:
            entries = [e.strip() for e in xff.split(",") if e.strip()]
            if entries:
                return entries[-1]
    return peer


def check_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    """Raise 429 when *key* exceeds *limit* events per *window_seconds*."""
    global _DISABLED_UNTIL
    now = time.monotonic()
    r = get_redis()
    if r is not None:
        try:
            window = int(time.time() // window_seconds)
            bucket = f"studio:rl:{key}:{window}"
            count = r.incr(bucket)
            if count == 1:
                r.expire(bucket, window_seconds + 1)
            if count > limit:
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please slow down.",
                )
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("Redis rate limit failed (%s); using in-process fallback", e)
            _DISABLED_UNTIL = now + 30

    # In-process fallback (dev / Redis outage)
    bucket = _local_buckets.setdefault(key, deque())
    cutoff = time.monotonic() - window_seconds
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please slow down.")
    bucket.append(time.monotonic())


def check_cooldown(key: str, *, cooldown_seconds: int = 120) -> None:
    """Enforce a strict cooldown between operations (e.g. deployments).

    Raises HTTP 429 with remaining seconds in detail and Retry-After header.
    """
    now = time.time()
    r = get_redis()
    if r is not None:
        try:
            redis_key = f"studio:cooldown:{key}"
            ttl = r.ttl(redis_key)
            if ttl > 0:
                raise HTTPException(
                    status_code=429,
                    detail=f"Deployment cooldown active. Please wait {ttl}s before deploying again.",
                    headers={"Retry-After": str(ttl)},
                )
            r.set(redis_key, "1", ex=cooldown_seconds)
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("Redis cooldown failed (%s); using in-process fallback", e)

    # In-process fallback
    last = _local_cooldowns.get(key)
    if last is not None:
        elapsed = now - last
        if elapsed < cooldown_seconds:
            remaining = int(cooldown_seconds - elapsed) + 1
            raise HTTPException(
                status_code=429,
                detail=f"Deployment cooldown active. Please wait {remaining}s before deploying again.",
                headers={"Retry-After": str(remaining)},
            )
    _local_cooldowns[key] = now


def get_cooldown_remaining(key: str, cooldown_seconds: int = 120) -> int:
    """Get remaining seconds for a cooldown key, or 0 if inactive."""
    r = get_redis()
    if r is not None:
        try:
            redis_key = f"studio:cooldown:{key}"
            ttl = r.ttl(redis_key)
            return max(0, int(ttl)) if ttl > 0 else 0
        except Exception:
            pass

    last = _local_cooldowns.get(key)
    if last is not None:
        remaining = int(cooldown_seconds - (time.time() - last))
        return max(0, remaining)
    return 0
