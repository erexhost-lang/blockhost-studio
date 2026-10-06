"""Cookie-session, runtime-gate, and snapshot-GC tests (offline, no live services)."""

import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest
from fastapi import Response
from fastapi.testclient import TestClient

from backend.trivia.config import settings


# --- auth cookie helpers ----------------------------------------------------------


def test_set_auth_cookie_is_httponly():
    from backend.trivia.api.auth import _set_auth_cookie

    resp = Response()
    _set_auth_cookie(resp, "tok-123")
    raw = resp.headers["set-cookie"]
    assert "studio_token=tok-123" in raw
    assert "httponly" in raw.lower()
    assert "samesite=lax" in raw.lower()
    assert "Path=/" in raw


def test_extract_token_bearer_wins_over_cookie():
    from fastapi import Request

    from backend.trivia.deps import _extract_token

    req = Request(scope={"type": "http", "headers": [(b"cookie", b"studio_token=cookie-tok")]})
    assert _extract_token(req, "bearer-tok") == "bearer-tok"
    assert _extract_token(req, None) == "cookie-tok"


def test_local_token_rejected_in_production_without_secret():
    """config has no default secret; the validator requires 32+ chars."""
    from backend.trivia.core.production import validate_production_settings

    snap = (settings.JWT_SECRET, settings.PRODUCTION_MODE)
    try:
        settings.JWT_SECRET = ""
        settings.PRODUCTION_MODE = True
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            validate_production_settings(settings)
    finally:
        settings.JWT_SECRET, settings.PRODUCTION_MODE = snap


# --- runtime limits (sandbox start gate) ------------------------------------------


class FakeRedis:
    """Minimal INCR/DECR/SET-NX/DELETE for the gate paths."""

    def __init__(self):
        self.counters: dict[str, int] = {}
        self.leases: dict[str, str] = {}

    def incr(self, key):
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    def decr(self, key):
        self.counters[key] = self.counters.get(key, 0) - 1
        return self.counters[key]

    def expire(self, key, ttl):
        pass

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.leases:
            return False
        self.leases[key] = value
        return True

    def delete(self, key):
        self.leases.pop(key, None)


@pytest.fixture
def fake_redis(monkeypatch):
    fr = FakeRedis()
    monkeypatch.setattr("backend.trivia.services.runtime_limits._redis", lambda: fr)
    monkeypatch.setattr("backend.trivia.services.runtime_limits.settings.SANDBOX_START_CONCURRENCY", 2)
    return fr


def test_start_slot_blocks_at_capacity(fake_redis):
    from backend.trivia.services.runtime_limits import sandbox_start_slot

    outcomes = []
    with sandbox_start_slot() as first:
        outcomes.append(first)
        with sandbox_start_slot() as second:
            outcomes.append(second)
            with sandbox_start_slot() as third:
                outcomes.append(third)
    assert outcomes == [True, True, False]
    assert fake_redis.counters["studio:sandbox:start-slots"] == 0  # all released


def test_single_flight_admits_first_only(fake_redis):
    from backend.trivia.services.runtime_limits import sandbox_single_flight

    with sandbox_single_flight("proj-1") as first:
        assert first is True
        with sandbox_single_flight("proj-1") as second:
            assert second is False
    # lease released after the outer block
    with sandbox_single_flight("proj-1") as third:
        assert third is True


def test_local_fallback_when_no_redis(monkeypatch):
    from backend.trivia.services import runtime_limits as rl

    monkeypatch.setattr(rl, "_redis", lambda: None)
    monkeypatch.setattr(rl.settings, "SANDBOX_START_CONCURRENCY", 1)
    with rl.sandbox_start_slot() as first:
        assert first is True
        with rl.sandbox_start_slot() as second:
            assert second is False
    with rl.sandbox_start_slot() as after_release:
        assert after_release is True


# --- snapshot GC -------------------------------------------------------------------


class MemoryBackend:
    """BlobBackend with list() — mirrors the S3/local contract."""

    def __init__(self):
        self.blobs: dict[tuple[str, str], bytes] = {}

    def put(self, project_id, blob_hash, payload):
        self.blobs[(str(project_id), blob_hash)] = payload

    def get(self, project_id, blob_hash):
        return self.blobs.get((str(project_id), blob_hash))

    def delete(self, project_id, blob_hash):
        self.blobs.pop((str(project_id), blob_hash), None)

    def list(self, older_than=None):
        return [k for k in self.blobs]


def test_local_disk_backend_list(tmp_path):
    from backend.trivia.services.snapshot_store import LocalDiskBlobBackend

    b = LocalDiskBlobBackend(tmp_path)
    b.put("proj-1", "a" * 64, b"x")
    b.put("proj-2", "b" * 64, b"y")
    listed = {h for _, h in b.list()}
    assert listed == {"a" * 64, "b" * 64}


def test_prune_orphan_blobs_deletes_unreferenced(tmp_path):
    """Old blobs not referenced by any Version row are GC'd; referenced stay."""

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from backend.trivia.db.models import Base, Version
    from backend.trivia.services.snapshot_store import SnapshotStore

    store = SnapshotStore(MemoryBackend())
    backend = store._blobs
    referenced = uuid.uuid4()
    orphan = uuid.uuid4()
    backend.put(str(referenced), "keep-hash", b"data")
    backend.put(str(orphan), "dead-hash", b"data")

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def _setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as session:
            session.add(Version(project_id=referenced, blob_hash="keep-hash", message="test"))
            await session.commit()

    asyncio.run(_setup())

    # Patch the session the GC imports at call time
    import backend.trivia.db.session as db_session_mod

    orig = db_session_mod.AsyncSessionLocal
    db_session_mod.AsyncSessionLocal = Session
    try:
        stats = asyncio.run(store.prune_orphan_blobs(min_age_days=0))
    finally:
        db_session_mod.AsyncSessionLocal = orig

    assert stats == {"scanned": 2, "deleted": 1}
    assert backend.get(str(referenced), "keep-hash") == b"data"
    assert backend.get(str(orphan), "dead-hash") is None


def test_backend_selection_prefers_local_without_s3(monkeypatch):
    from backend.trivia.services.snapshot_store import (
        LocalDiskBlobBackend,
        _default_backend,
    )

    monkeypatch.setattr(settings, "S3_BUCKET", "")
    assert isinstance(_default_backend(), LocalDiskBlobBackend)


# --- shared rate limiter -----------------------------------------------------------


def test_rate_limit_local_fallback_raises_429(monkeypatch):
    from backend.trivia.services import rate_limit as rl

    monkeypatch.setattr(rl, "get_redis", lambda: None)
    for i in range(3):
        rl.check_rate_limit("t:local", limit=3, window_seconds=60)
    import httpx

    try:
        rl.check_rate_limit("t:local", limit=3, window_seconds=60)
        raised = False
    except HTTPExceptionAlias as e:
        raised = e.status_code == 429
    assert raised


from fastapi import HTTPException as HTTPExceptionAlias  # noqa: E402


def test_rate_limit_redis_window(monkeypatch):
    from backend.trivia.services import rate_limit as rl

    class FakeRedis:
        def __init__(self):
            self.counts = {}

        def incr(self, key):
            self.counts[key] = self.counts.get(key, 0) + 1
            return self.counts[key]

        def expire(self, key, ttl):
            pass

    fake = FakeRedis()
    monkeypatch.setattr(rl, "get_redis", lambda: fake)
    for _ in range(5):
        rl.check_rate_limit("t:redis", limit=5, window_seconds=60)
    import httpx

    try:
        rl.check_rate_limit("t:redis", limit=5, window_seconds=60)
        raised = False
    except HTTPExceptionAlias as e:
        raised = e.status_code == 429
    assert raised


def test_client_ip_trusts_xff_only_from_trusted_proxy():
    """Direct peers with a spoofed XFF must NOT influence the key; trusted
    proxy peers use the rightmost XFF entry (what the edge itself saw)."""
    from backend.trivia.services.rate_limit import get_client_ip

    class R:
        def __init__(self, peer):
            self.headers = {"x-forwarded-for": "1.2.3.4, 5.6.7.8"}
            self.client = type("C", (), {"host": peer})()

    # Direct connection from a random host: XFF is attacker-controlled noise.
    assert get_client_ip(R("7.7.7.7")) == "7.7.7.7"
    # Behind the trusted edge (Caddy on loopback): rightmost entry wins.
    assert get_client_ip(R("127.0.0.1")) == "5.6.7.8"
    # No XFF at all falls back to the peer.
    R2 = type("R2", (), {"headers": {}, "client": type("C", (), {"host": "9.9.9.9"})()})
    assert get_client_ip(R2()) == "9.9.9.9"
