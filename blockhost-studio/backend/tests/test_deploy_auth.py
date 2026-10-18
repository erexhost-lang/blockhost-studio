"""Tests for deploy endpoint cookie and bearer token authentication."""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest
from httpx import ASGITransport, AsyncClient

from backend.trivia.core.security import create_access_token
from backend.trivia.deps import AUTH_COOKIE
from backend.trivia.db.models import User, Project
from backend.trivia.main import app
from backend.trivia.deps import get_db, get_current_user


@pytest.mark.anyio
async def test_deploy_accepts_cookie_token(tmp_path, monkeypatch):
    """Verify that deploy_to_blockhost extracts token from studio_token cookie."""
    test_user_id = uuid.uuid4()
    test_project_id = uuid.uuid4()
    token = create_access_token(data={"sub": str(test_user_id)})

    workspace_dir = tmp_path / "workspace"
    workspace_dir.mkdir()
    (workspace_dir / "package.json").write_text('{"name": "test-app"}')

    fake_user = User(id=test_user_id, email="test@blockhost.dev", is_active=True)
    fake_project = Project(
        id=test_project_id,
        owner_id=test_user_id,
        name="test-project",
        workspace_path=str(workspace_dir),
    )

    # Stub DB and auth
    class DummyDB:
        async def execute(self, q):
            class Res:
                def scalar_one_or_none(self):
                    return fake_project
            return Res()

        async def commit(self):
            pass

    async def override_get_db():
        yield DummyDB()

    async def override_get_current_user():
        return fake_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Mock Blockhost PaaS calls to verify token is passed correctly
    captured_tokens = []

    async def fake_ensure_blockhost_project(*, token, name, existing_id=None):
        captured_tokens.append(token)
        return {"id": "bh-proj-123"}

    async def fake_ensure_blockhost_app(*, token, name, blockhost_project_id, existing_deployment_id=None):
        captured_tokens.append(token)
        return {"id": "dep-456", "public_url": "test.blockhost.nx.kg", "default_domain": "test.blockhost.nx.kg", "state": "building"}

    async def fake_upload_app_source(*, token, deployment_id, bundle):
        captured_tokens.append(token)

    async def fake_trigger_app_deploy(*, token, deployment_id):
        captured_tokens.append(token)
        return {"id": "dep-456", "public_url": "test.blockhost.nx.kg", "state": "building"}

    monkeypatch.setattr("backend.trivia.api.projects.ensure_blockhost_project", fake_ensure_blockhost_project)
    monkeypatch.setattr("backend.trivia.api.projects.ensure_blockhost_app", fake_ensure_blockhost_app)
    monkeypatch.setattr("backend.trivia.api.projects.upload_app_source", fake_upload_app_source)
    monkeypatch.setattr("backend.trivia.api.projects.trigger_app_deploy", fake_trigger_app_deploy)
    monkeypatch.setattr("backend.trivia.api.projects.settings.BLOCKHOST_API_URL", "http://127.0.0.1:8080")

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Without cookie or header -> 401
            res_no_auth = await client.post(f"/api/projects/{test_project_id}/deploy")
            assert res_no_auth.status_code == 401

            # 2. With studio_token cookie -> 200 OK
            client.cookies.set(AUTH_COOKIE, token)
            res_cookie = await client.post(f"/api/projects/{test_project_id}/deploy")
            assert res_cookie.status_code == 200, res_cookie.text
            assert res_cookie.json()["status"] == "building"
            assert captured_tokens[0] == token

            # 3. Deployment status with cookie -> 200 OK
            async def fake_get_app_status(*, token, deployment_id):
                return {"public_url": "test.blockhost.nx.kg", "state": "running"}

            monkeypatch.setattr("backend.trivia.api.projects.get_app_status", fake_get_app_status)
            res_status = await client.get(f"/api/projects/{test_project_id}/deployment-status")
            assert res_status.status_code == 200
            assert res_status.json()["state"] == "running"
    finally:
        app.dependency_overrides.clear()
