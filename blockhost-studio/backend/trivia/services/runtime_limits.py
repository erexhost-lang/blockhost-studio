"""Cross-process limits for sandbox startup, backed by Redis with an
in-process fallback (single-worker dev / Redis outage).

Two protections live here:
  - SANDBOX_START_CONCURRENCY: a global cap on sandboxes being started at once
    (each start forks docker + npm; unbounded parallel starts fork-bomb hosts).
  - per-project single-flight: parallel preview hits for one project must not
    double-run ``docker run`` (the old TOCTOU-style duplicate container bug).

Redis counters use INCR/EXPIRE with a safety TTL so a crashed process cannot
leak slots forever; every failure degrades to per-process behavior, exactly
like Blockhost's api_cache pattern.
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager

from backend.trivia.config import settings

logger = logging.getLogger(__name__)

_SLOT_KEY = "studio:sandbox:start-slots"
_SLOT_TTL = 120  # seconds — a slot older than this was leaked by a dead worker
_SINGLE_KEY = "studio:sandbox:single:{project_id}"
_SINGLE_TTL = 30

_client = None
_disabled_until = 0.0


def _redis():
    global _client, _disabled_until
    if not settings.REDIS_URL:
        return None
    now = time.monotonic()
    if now < _disabled_until:
        return None
    if _client is None:
        try:
            import redis

            _client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
        except Exception as e:
            logger.warning("Redis client unavailable: %s", e)
            _disabled_until = now + 30
            return None
    return _client


def _disable(err: Exception, action: str) -> None:
    global _disabled_until
    logger.warning("Redis %s failed (%s); degrading to in-process limits", action, err)
    _disabled_until = time.monotonic() + 30


_local_slots = {"n": 0}
_local_single: set[str] = set()


@contextmanager
def _local_slot():
    _local_slots["n"] += 1
    try:
        yield True
    finally:
        _local_slots["n"] -= 1


@contextmanager
def sandbox_start_slot():
    """Yield when a global start slot is acquired; blocks by refusing (False)."""
    r = _redis()
    if r is None:
        if _local_slots["n"] >= settings.SANDBOX_START_CONCURRENCY:
            yield False
            return
        with _local_slot():
            yield True
        return
    try:
        current = r.incr(_SLOT_KEY)
        if current == 1:
            r.expire(_SLOT_KEY, _SLOT_TTL)
        if current > settings.SANDBOX_START_CONCURRENCY:
            r.decr(_SLOT_KEY)
            yield False
            return
    except Exception as e:
        _disable(e, "slot acquire")
        with _local_slot():
            yield True
        return
    try:
        yield True
    finally:
        try:
            r.decr(_SLOT_KEY)
        except Exception as e:
            _disable(e, "slot release")


@contextmanager
def sandbox_single_flight(project_id: str):
    """Yield True once per project; parallel callers yield False (skip start)."""
    r = _redis()
    key = _SINGLE_KEY.format(project_id=project_id)
    if r is None:
        if project_id in _local_single:
            yield False
            return
        _local_single.add(project_id)
        try:
            yield True
        finally:
            _local_single.discard(project_id)
        return
    try:
        acquired = r.set(key, "1", nx=True, ex=_SINGLE_TTL)
    except Exception as e:
        _disable(e, "single-flight")
        if project_id in _local_single:
            yield False
            return
        _local_single.add(project_id)
        try:
            yield True
        finally:
            _local_single.discard(project_id)
        return
    if not acquired:
        yield False
        return
    try:
        yield True
    finally:
        try:
            r.delete(key)
        except Exception as e:
            _disable(e, "single-flight release")


def get_redis():
    """Public accessor for the shared Redis client (None when disabled/unset)."""
    return _redis()
