"""Preview isolation tests: signed ?pt= bootstrap, cookie exchange, project binding.

Runs offline against the preview app's ASGI transport — no Docker, no DB writes
beyond what the sandbox manager stubs.
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest
from httpx import ASGITransport, AsyncClient

from backend.trivia.services import preview_tokens


PROJECT_ID = uuid.uuid4()
USER_ID = uuid.uuid4()


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch):
    monkeypatch.setattr("backend.trivia.config.settings.JWT_SECRET", "test-secret-test-secret-test-secret-32")
    monkeypatch.setattr("backend.trivia.config.settings.JWT_SECRET_KEY", None)


@pytest.fixture
def _no_sandbox(monkeypatch):
    """Stub sandbox manager so preview hits don't need Docker."""

    async def fake_get_sandbox_port(project_id):
        return 39999

    import backend.trivia.api.preview as preview_mod

    monkeypatch.setattr(preview_mod, "_get_sandbox_port", fake_get_sandbox_port)
    monkeypatch.setattr(
        preview_mod.sandbox_manager, "_get_docker_mapped_port", lambda *a, **k: 39999
    )
    monkeypatch.setattr(
        preview_mod.sandbox_manager, "is_sandbox_running", lambda *a, **k: True
    )


def _client(**kwargs) -> AsyncClient:
    from backend.trivia.preview_app import app

    return AsyncClient(transport=ASGITransport(app=app), base_url="http://pv.test", **kwargs)


def _authed_client() -> AsyncClient:
    token = preview_tokens.create_preview_token(PROJECT_ID, USER_ID)
    return _client()


import asyncio


def test_missing_token_is_401():
    async def run():
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/")
        assert resp.status_code == 401

    asyncio.run(run())


def test_valid_pt_token_reaches_proxy_and_sets_cookie(_no_sandbox):
    async def run():
        token = preview_tokens.create_preview_token(PROJECT_ID, USER_ID)
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/", params={"pt": token})
        assert resp.status_code in (200, 503), resp.text
        set_cookie = resp.headers.get("set-cookie", "")
        assert preview_tokens.preview_cookie_name(PROJECT_ID) in set_cookie
        assert "HttpOnly" in set_cookie
        assert f"Path=/preview/{PROJECT_ID}" in set_cookie

    asyncio.run(run())


def test_wrong_project_token_rejected():
    async def run():
        other = uuid.uuid4()
        token = preview_tokens.create_preview_token(other, USER_ID)
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/", params={"pt": token})
        assert resp.status_code == 401

    asyncio.run(run())


def test_expired_token_rejected():
    async def run():
        token = preview_tokens.create_preview_token(PROJECT_ID, USER_ID, ttl_seconds=-10)
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/", params={"pt": token})
        assert resp.status_code == 401

    asyncio.run(run())


def test_garbage_token_rejected():
    async def run():
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/", params={"pt": "not-a-jwt"})
        assert resp.status_code == 401

    asyncio.run(run())


def test_access_token_type_is_not_a_preview_token():
    """A dashboard auth JWT must never open a preview (type binding)."""
    async def run():
        from jose import jwt as jose_jwt

        forged = jose_jwt.encode(
            {"sub": str(USER_ID), "type": "access", "project": str(PROJECT_ID)},
            "test-secret-test-secret-test-secret-32",
            algorithm="HS256",
        )
        async with _client() as c:
            resp = await c.get(f"/preview/{PROJECT_ID}/", params={"pt": forged})
        assert resp.status_code == 401

    asyncio.run(run())


def test_token_verification_unit():
    token = preview_tokens.create_preview_token(PROJECT_ID, USER_ID)
    assert preview_tokens.verify_preview_token(token, PROJECT_ID)
    assert not preview_tokens.verify_preview_token(token, uuid.uuid4())
