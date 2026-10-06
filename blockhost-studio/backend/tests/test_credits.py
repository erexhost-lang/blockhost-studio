"""Credit settlement + token capture tests (offline, no DB)."""

import asyncio
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.trivia.agent.graph import LiteLLMChatModel, _capture_msg_usage  # noqa: E402
from backend.trivia.services import credits as credits_svc  # noqa: E402


@pytest.fixture
def platform_settings(monkeypatch):
    """Make the credits service think Blockhost is configured."""
    monkeypatch.setattr(credits_svc.settings, "BLOCKHOST_API_URL", "http://blockhost.test:8080")
    monkeypatch.setattr(credits_svc.settings, "BLOCKHOST_INTERNAL_TOKEN", "test-worker-token")


def _mock_client(post_response=None, post_exc=None):
    client = MagicMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    if post_exc is not None:
        client.post = AsyncMock(side_effect=post_exc)
    else:
        client.post = AsyncMock(return_value=post_response)
    return client


# --- token capture ------------------------------------------------------------


def test_litellm_model_records_usage_into_tracker():
    tracker = {"prompt_tokens": 0, "completion_tokens": 0}
    model = LiteLLMChatModel(model="openai/glm-5.3-flash", api_key="nvapi-test")
    model._usage_tracker = tracker

    usage = SimpleNamespace(prompt_tokens=120, completion_tokens=45)
    model._record_usage(usage)
    model._record_usage(usage)  # agent loop makes multiple calls

    assert tracker == {"prompt_tokens": 240, "completion_tokens": 90}


def test_litellm_model_ignores_usage_without_tracker():
    model = LiteLLMChatModel(model="openai/glm-5.3-flash", api_key="nvapi-test")
    model._record_usage(SimpleNamespace(prompt_tokens=5, completion_tokens=5))  # must not raise


def test_capture_msg_usage_reads_langchain_metadata():
    tracker = {"prompt_tokens": 0, "completion_tokens": 0}
    msg = SimpleNamespace(usage_metadata={"input_tokens": 10, "output_tokens": 3, "total_tokens": 13})
    _capture_msg_usage(msg, tracker)
    assert tracker == {"prompt_tokens": 10, "completion_tokens": 3}


def test_capture_msg_usage_tolerates_missing_metadata():
    tracker = {"prompt_tokens": 1, "completion_tokens": 1}
    _capture_msg_usage(SimpleNamespace(), tracker)  # no usage_metadata -> no-op
    _capture_msg_usage("not a message", tracker)
    assert tracker == {"prompt_tokens": 1, "completion_tokens": 1}


# --- settlement ----------------------------------------------------------------


async def _run_settle_spend_success(platform_settings, monkeypatch):
    resp = MagicMock(status_code=200, json=lambda: {"balance": 925, "charged_credits": 75})
    client = _mock_client(post_response=resp)
    monkeypatch.setattr(credits_svc.httpx, "AsyncClient", lambda timeout: client)
    refresh = AsyncMock()
    monkeypatch.setattr(credits_svc, "_refresh_local_balance", refresh)

    result = await credits_svc.settle_spend(
        user_id=uuid.uuid4(),
        model="gpt-4o",
        prompt_tokens=100_000,
        completion_tokens=50_000,
        idempotency_key="trivia-test-1",
    )

    assert result == {"settled": True, "queued": False, "balance": 925}
    refresh.assert_awaited_once()
    # Authorization must carry the shared worker token
    assert client.post.call_args.kwargs["headers"]["Authorization"] == "Bearer test-worker-token"


async def _run_settle_spend_network_failure_queues(platform_settings, monkeypatch):
    client = _mock_client(post_exc=httpx.ConnectError("down"))
    monkeypatch.setattr(credits_svc.httpx, "AsyncClient", lambda timeout: client)
    queue = AsyncMock()
    monkeypatch.setattr(credits_svc, "_queue_pending_spend", queue)

    result = await credits_svc.settle_spend(
        user_id=uuid.uuid4(),
        model="gpt-4o",
        prompt_tokens=10,
        completion_tokens=10,
        idempotency_key="trivia-test-2",
    )

    assert result["settled"] is False and result["queued"] is True
    queue.assert_awaited_once()


async def _run_settle_spend_402_raises(platform_settings, monkeypatch):
    resp = MagicMock(status_code=402, json=lambda: {"detail": "Insufficient credit balance"})
    client = _mock_client(post_response=resp)
    monkeypatch.setattr(credits_svc.httpx, "AsyncClient", lambda timeout: client)
    queue = AsyncMock()
    monkeypatch.setattr(credits_svc, "_queue_pending_spend", queue)

    with pytest.raises(credits_svc.CreditSpendError):
        await credits_svc.settle_spend(
            user_id=uuid.uuid4(),
            model="gpt-4o",
            prompt_tokens=10,
            completion_tokens=10,
            idempotency_key="trivia-test-3",
        )
    queue.assert_not_awaited()  # a 402 must not poison the retry queue


async def _run_settle_spend_noop_without_config(monkeypatch):
    monkeypatch.setattr(credits_svc.settings, "BLOCKHOST_API_URL", "")
    result = await credits_svc.settle_spend(
        user_id=uuid.uuid4(),
        model="gpt-4o",
        prompt_tokens=10,
        completion_tokens=10,
        idempotency_key="trivia-test-4",
    )
    assert result == {"settled": False, "queued": False, "balance": None}


# Sync pytest wrappers (pytest-asyncio is not installed)
def test_settle_spend_success(platform_settings, monkeypatch):
    asyncio.run(_run_settle_spend_success(platform_settings, monkeypatch))


def test_settle_spend_network_failure_queues(platform_settings, monkeypatch):
    asyncio.run(_run_settle_spend_network_failure_queues(platform_settings, monkeypatch))


def test_settle_spend_402_raises(platform_settings, monkeypatch):
    asyncio.run(_run_settle_spend_402_raises(platform_settings, monkeypatch))


def test_settle_spend_noop_without_config(monkeypatch):
    asyncio.run(_run_settle_spend_noop_without_config(monkeypatch))
