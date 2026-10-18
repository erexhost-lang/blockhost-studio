"""Production-mode validation tests: Studio must fail closed on insecure config."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest

from backend.trivia.config import Settings
from backend.trivia.core.production import validate_production_settings


def _prod_settings(**overrides) -> Settings:
    base = dict(
        DATABASE_URL="postgresql+psycopg://studio:pw@db:5432/studio",
        JWT_SECRET="x" * 40,
        PRODUCTION_MODE=True,
        BLOCKHOST_AUTH_URL="https://api.blockhost.io",
        BLOCKHOST_INTERNAL_TOKEN="t" * 40,
        SANDBOX_EGRESS="proxy",
        SANDBOX_GROUP_GID=1000,
        DB_STUDIO_ALLOW_PRIVATE_HOSTS=False,
        CORS_ORIGINS="https://studio.example.com",
        PREVIEW_PUBLIC_ORIGIN="https://preview.example.com",
    )
    base.update(overrides)
    return Settings(**base)


def test_valid_production_config_passes(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: type("Res", (), {"returncode": 0})())
    validate_production_settings(_prod_settings())


def test_dev_mode_never_validated():
    # Deliberately broken settings must not raise outside production mode.
    s = Settings(JWT_SECRET="", PRODUCTION_MODE=False)
    validate_production_settings(s)


def test_example_env_placeholder_secret_rejected():
    # The .env.example placeholder used to pass the length check (39 chars).
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        validate_production_settings(
            _prod_settings(JWT_SECRET="dev-jwt-secret-key-change-in-production")
        )


def test_world_writable_workspace_config_rejected():
    with pytest.raises(RuntimeError, match="SANDBOX_GROUP_GID"):
        validate_production_settings(_prod_settings(SANDBOX_GROUP_GID=0))


def test_private_db_hosts_rejected_in_production():
    with pytest.raises(RuntimeError, match="DB_STUDIO_ALLOW_PRIVATE_HOSTS"):
        validate_production_settings(_prod_settings(DB_STUDIO_ALLOW_PRIVATE_HOSTS=True))


def test_missing_jwt_secret_rejected():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        validate_production_settings(_prod_settings(JWT_SECRET=""))


def test_short_jwt_secret_rejected():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        validate_production_settings(_prod_settings(JWT_SECRET="short"))


def test_missing_blockhost_token_rejected():
    with pytest.raises(RuntimeError, match="BLOCKHOST_INTERNAL_TOKEN"):
        validate_production_settings(_prod_settings(BLOCKHOST_INTERNAL_TOKEN=""))


def test_open_egress_rejected():
    with pytest.raises(RuntimeError, match="SANDBOX_EGRESS"):
        validate_production_settings(_prod_settings(SANDBOX_EGRESS="open"))


def test_http_preview_origin_rejected():
    with pytest.raises(RuntimeError, match="PREVIEW_PUBLIC_ORIGIN"):
        validate_production_settings(_prod_settings(PREVIEW_PUBLIC_ORIGIN="http://preview.example.com"))


def test_missing_preview_origin_rejected():
    with pytest.raises(RuntimeError, match="PREVIEW_PUBLIC_ORIGIN"):
        validate_production_settings(_prod_settings(PREVIEW_PUBLIC_ORIGIN=None))


def test_all_errors_reported_together():
    with pytest.raises(RuntimeError) as excinfo:
        validate_production_settings(
            _prod_settings(JWT_SECRET="", BLOCKHOST_INTERNAL_TOKEN="", SANDBOX_EGRESS="open")
        )
    msg = str(excinfo.value)
    assert "JWT_SECRET" in msg and "BLOCKHOST_INTERNAL_TOKEN" in msg and "SANDBOX_EGRESS" in msg


def test_sqlite_rejected_in_production():
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        validate_production_settings(
            _prod_settings(DATABASE_URL="sqlite+aiosqlite:///./trivia.db")
        )
