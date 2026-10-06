"""Regression tests for the 2026-10-04 security audit fixes.

C1 platform-key exfiltration via user base_url, C2 SQL-console escape to the
platform DB, H2 unverified-Google-email account binding, L2 sandbox project-id
validation.
"""

import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi import HTTPException

from backend.trivia.config import settings


# ---------------------------------------------------------------------------
# C1: the platform LLM key must never be attached to a caller-chosen base_url.
# ---------------------------------------------------------------------------


def test_platform_key_never_leaks_to_user_base_url(monkeypatch):
    from backend.trivia.agent.graph import _resolve_llm_credentials

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-platform-secret", raising=False)

    key, base = _resolve_llm_credentials(None, "https://attacker.example/v1")
    assert key == "local"  # placeholder only — never the platform key
    assert base == "https://attacker.example/v1"


def test_platform_run_uses_platform_key(monkeypatch):
    from backend.trivia.agent.graph import _resolve_llm_credentials

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-platform-secret", raising=False)
    key, _ = _resolve_llm_credentials(None, None)
    assert key == "sk-platform-secret"


def test_byok_uses_caller_key_and_url():
    from backend.trivia.agent.graph import _resolve_llm_credentials

    key, base = _resolve_llm_credentials("sk-user", "https://relay.example/v1")
    assert key == "sk-user"
    assert base == "https://relay.example/v1"


def test_unconfigured_platform_key_is_none(monkeypatch):
    from backend.trivia.agent.graph import _resolve_llm_credentials

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "", raising=False)
    key, _ = _resolve_llm_credentials(None, None)
    assert key is None


# ---------------------------------------------------------------------------
# C2: the SQL console must not reach the platform DB or internal networks.
# ---------------------------------------------------------------------------


def _ws(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    ws.mkdir(exist_ok=True)
    return ws


def test_sqlite_outside_workspace_rejected(tmp_path):
    from backend.trivia.api.projects import _validate_db_target

    with pytest.raises(HTTPException) as exc:
        _validate_db_target(f"sqlite:///{tmp_path / 'trivia.db'}", _ws(tmp_path))
    assert exc.value.status_code == 400


def test_sqlite_inside_workspace_allowed(tmp_path):
    from backend.trivia.api.projects import _validate_db_target

    _validate_db_target("sqlite:///db.sqlite3", _ws(tmp_path))
    _validate_db_target(f"sqlite:///{_ws(tmp_path) / 'db.sqlite3'}", tmp_path)


def test_loopback_postgres_rejected_when_private_hosts_disallowed(tmp_path, monkeypatch):
    from backend.trivia.api.projects import _validate_db_target

    monkeypatch.setattr(settings, "DB_STUDIO_ALLOW_PRIVATE_HOSTS", False, raising=False)
    monkeypatch.setattr(settings, "DB_STUDIO_ALLOWED_HOSTS", "", raising=False)
    with pytest.raises(HTTPException) as exc:
        _validate_db_target("postgresql://u:p@127.0.0.1:5432/studio", _ws(tmp_path))
    assert exc.value.status_code == 400


def test_private_host_allowed_in_dev_mode(tmp_path, monkeypatch):
    from backend.trivia.api.projects import _validate_db_target

    monkeypatch.setattr(settings, "DB_STUDIO_ALLOW_PRIVATE_HOSTS", True, raising=False)
    # Dev default (local-fallback Postgres provisioning) keeps working.
    _validate_db_target("postgresql://u:p@127.0.0.1:5432/app", _ws(tmp_path))


def test_public_host_allowed_when_private_hosts_disallowed(tmp_path, monkeypatch):
    from backend.trivia.api.projects import _validate_db_target

    monkeypatch.setattr(settings, "DB_STUDIO_ALLOW_PRIVATE_HOSTS", False, raising=False)
    _validate_db_target("postgresql://u:p@8.8.8.8:5432/app", _ws(tmp_path))


def test_dns_name_resolving_to_private_ip_rejected(tmp_path, monkeypatch):
    """A hostname is not enough to escape the private-host rule: resolve it."""
    import socket as _socket

    from backend.trivia.api.projects import _validate_db_target

    monkeypatch.setattr(settings, "DB_STUDIO_ALLOW_PRIVATE_HOSTS", False, raising=False)

    class _GAIResult:
        def __init__(self, ip):
            self._ip = ip

        def __getitem__(self, idx):
            if idx == 4:
                return (self._ip, 0)
            return None

    def fake_getaddrinfo(host, port):
        return [_GAIResult("10.0.0.5")]

    monkeypatch.setattr(_socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(HTTPException):
        _validate_db_target("postgresql://u:p@db.evil.example:5432/app", _ws(tmp_path))


def test_allowed_hosts_pattern_bypass(tmp_path, monkeypatch):
    from backend.trivia.api.projects import _validate_db_target

    monkeypatch.setattr(settings, "DB_STUDIO_ALLOW_PRIVATE_HOSTS", False, raising=False)
    monkeypatch.setattr(
        settings, "DB_STUDIO_ALLOWED_HOSTS", "db-*.blockhost.internal", raising=False
    )
    _validate_db_target(
        "postgresql://u:p@db-7.blockhost.internal:5432/app", _ws(tmp_path)
    )


# ---------------------------------------------------------------------------
# H2: local Google login must refuse unverified emails.
# ---------------------------------------------------------------------------


class _FakeTokenInfoResponse:
    def __init__(self, payload):
        self._payload = payload
        self.status_code = 200

    def json(self):
        return self._payload


def test_google_login_rejects_unverified_email(monkeypatch):
    """tokeninfo returns aud-ok but email_verified=false → 401, no binding."""
    import asyncio

    import httpx as _httpx

    from backend.trivia.api.auth import google_login
    from backend.trivia.schemas.auth import GoogleLoginRequest

    payload = {
        "aud": settings.GOOGLE_CLIENT_ID,
        "sub": "attacker-sub",
        "email": "victim@example.com",
        "email_verified": "false",
    }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, *a, **kw):
            return _FakeTokenInfoResponse(payload)

    monkeypatch.setattr(_httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(settings, "BLOCKHOST_AUTH_URL", None, raising=False)
    monkeypatch.setattr(settings, "BLOCKHOST_API_URL", None, raising=False)

    async def _run():
        await google_login(GoogleLoginRequest(id_token="fake"), db=None, response=None)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(_run())
    assert exc.value.status_code == 401
    assert "not verified" in str(exc.value.detail)


# ---------------------------------------------------------------------------
# L2: sandbox manager refuses non-UUID project ids before touching paths/shell.
# ---------------------------------------------------------------------------


def test_sandbox_manager_rejects_non_uuid_project_id(tmp_path):
    from backend.trivia.sandbox.manager import SandboxUnavailableError, SandboxManager

    mgr = SandboxManager(workspaces_dir=str(tmp_path / "workspaces"))
    evil = "../escape"
    with pytest.raises(SandboxUnavailableError):
        mgr.init_workspace(evil)
    with pytest.raises(SandboxUnavailableError):
        mgr.start_sandbox(evil)
    with pytest.raises(SandboxUnavailableError):
        mgr.get_sandbox_logs(evil)
    with pytest.raises(SandboxUnavailableError):
        mgr.exec_in_sandbox(evil, ["ls"])
    with pytest.raises(SandboxUnavailableError):
        mgr.stop_sandbox(project_id=evil)
    # A real UUID passes validation (may raise FileNotFoundError for a missing
    # workspace on start_sandbox, but never the invalid-id error).
    real = str(uuid.uuid4())
    with pytest.raises(FileNotFoundError):
        mgr.start_sandbox(real)


def test_sandbox_manager_accepts_real_uuid_paths(tmp_path):
    from backend.trivia.sandbox import manager as mgr_mod

    pid = str(uuid.uuid4())
    assert mgr_mod._validate_project_id(pid) == pid
