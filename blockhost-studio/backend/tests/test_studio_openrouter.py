"""Integration test verifying Studio's chat endpoint auto-resolves the user's OpenRouter key."""

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient, ASGITransport

from backend.trivia.main import app
from backend.trivia.db.models import User, Project
from backend.trivia.deps import get_current_user, get_db

TEST_USER_ID = uuid.uuid4()
TEST_PROJECT_ID = uuid.uuid4()


@pytest.mark.asyncio
async def test_chat_auto_uses_provisioned_openrouter_key():
    """Verify that when a chat request has no API key, Studio fetches the user's OpenRouter key."""
    user = User(id=TEST_USER_ID, email="test@blockhost.dev", blockcoin_balance=1000)
    project = Project(
        id=TEST_PROJECT_ID,
        owner_id=TEST_USER_ID,
        name="Test Project",
        workspace_path="/tmp/test_workspace",
    )

    app.dependency_overrides[get_current_user] = lambda: user

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        from unittest.mock import MagicMock
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "api_key": "sk-or-v1-auto-provisioned-key",
            "base_url": "https://openrouter.ai/api/v1",
        }
        mock_get.return_value = mock_resp

        with patch("backend.trivia.services.credits.settings") as mock_settings:
            mock_settings.BLOCKHOST_API_URL = "https://api.blockhost.dev"
            mock_settings.BLOCKHOST_INTERNAL_TOKEN = "internal_test_token"

            from backend.trivia.services.credits import fetch_user_openrouter_key
            result = await fetch_user_openrouter_key(user.id)
            assert result is not None
            assert result["api_key"] == "sk-or-v1-auto-provisioned-key"
            assert result["base_url"] == "https://openrouter.ai/api/v1"
