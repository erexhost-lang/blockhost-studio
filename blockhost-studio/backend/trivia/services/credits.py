"""Credit settlement: Blockhost is the source of truth for platform AI spend.

Blockhost Studio counts tokens during a prompt run (agent/graph.py), then settles the
cost against Blockhost's /api/internal/credits/spend once per prompt. When
Blockhost is unreachable the spend is queued in pending_credit_spends and a
background task retries until Blockhost confirms — a transient outage must
never lose revenue. 1 credit = $0.01 USD; pricing itself lives server-side on
Blockhost (model_prices) so products can't underreport.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.trivia.config import settings
from backend.trivia.db.models import PendingCreditSpend, User
from backend.trivia.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

SPEND_TIMEOUT_SECONDS = 5.0


class CreditSpendError(Exception):
    """Settlement failed and was NOT queued (e.g. balance genuinely exhausted)."""

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


def _internal_base() -> Optional[str]:
    return (settings.BLOCKHOST_API_URL or "").strip().rstrip("/") or None


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.BLOCKHOST_INTERNAL_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "BlockhostStudio/1.0",
    }


async def fetch_blockhost_balance(user_id: uuid.UUID, timeout: float = 2.0) -> Optional[int]:
    """Pre-flight balance from Blockhost; None when unavailable (caller falls back to local cache)."""
    base = _internal_base()
    if not base or not settings.BLOCKHOST_INTERNAL_TOKEN:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(f"{base}/api/internal/credits/balance/{user_id}", headers=_headers())
    except httpx.RequestError:
        return None
    if resp.status_code != 200:
        return None
    try:
        data = resp.json()
        if "ai_credits_balance" in data:
            return int(data.get("ai_credits_balance"))
        return int(data.get("balance"))
    except Exception:
        return None


def get_model_credit_cost(model: str | None) -> int:
    """Pre-flight credit cost: 1 for fast models (Gemini Flash, DeepSeek V3), 5 for heavy models (Claude Sonnet)."""
    m = (model or "").lower()
    if any(k in m for k in ("sonnet", "opus", "gpt-4o", "claude-3-7", "claude-3.7", "claude-3-5")):
        return 5
    return 1


async def _refresh_local_ai_credits_balance(user_id: uuid.UUID, balance: Any) -> None:
    """Keep the local ai_credits_balance aligned with Blockhost."""
    if balance is None:
        return
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                User.__table__.update()
                .where(User.id == user_id)
                .values(ai_credits_balance=int(balance))
            )
            await session.commit()
    except Exception:
        logger.exception("Failed to refresh local ai credit balance cache")


async def meter_prompt(
    *,
    user_id: uuid.UUID,
    model: str,
    is_byok: bool = False,
    byok_key: Optional[str] = None,
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Pre-flight metering for AI prompts.

    BYOK charges 0 credits.
    Managed AI deducts 1 credit (fast models) or 5 credits (heavy models).
    Raises CreditSpendError if credits <= 0 or insufficient.
    """
    if is_byok or byok_key:
        return {"charged_credits": 0, "balance": None, "status": "ok", "mode": "byok"}

    base = _internal_base()
    payload = {
        "user_id": str(user_id),
        "model": model,
        "is_byok": is_byok,
        "byok_key": byok_key,
    }
    if base and settings.BLOCKHOST_INTERNAL_TOKEN:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{base}/api/internal/credits/meter-prompt",
                    json=payload,
                    headers=_headers(),
                )
            if resp.status_code == 200:
                data = resp.json()
                if "balance" in data:
                    await _refresh_local_ai_credits_balance(user_id, data["balance"])
                return data
            if resp.status_code == 402:
                raise CreditSpendError(
                    "AI credits exhausted. Top up $6 for 500 credits or switch to a local BYOK key in bh."
                )
        except CreditSpendError:
            raise
        except Exception as exc:
            logger.warning("Could not reach Blockhost internal meter-prompt: %s", exc)

    # Local fallback when Blockhost is unreachable
    cost = get_model_credit_cost(model)
    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise CreditSpendError("User not found")
        current_bal = getattr(user, "ai_credits_balance", 0) or 0
        if current_bal <= 0 or current_bal < cost:
            raise CreditSpendError(
                "AI credits exhausted. Top up $6 for 500 credits or switch to a local BYOK key in bh."
            )
        user.ai_credits_balance = current_bal - cost
        await session.commit()
        return {
            "charged_credits": cost,
            "balance": user.ai_credits_balance,
            "status": "ok",
            "mode": "managed",
        }


async def fetch_user_openrouter_key(user_id: uuid.UUID, timeout: float = 4.0) -> Optional[dict[str, Any]]:
    """Retrieve or provision the user's dedicated OpenRouter API key from Blockhost."""
    base = _internal_base()
    if not base or not settings.BLOCKHOST_INTERNAL_TOKEN:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(f"{base}/api/internal/credits/user-key/{user_id}", headers=_headers())
        if resp.status_code == 200:
            return resp.json()
    except Exception as exc:
        logger.warning("Failed to fetch user OpenRouter key from Blockhost: %s", exc)
    return None


async def sync_user_openrouter_usage(user_id: uuid.UUID, timeout: float = 4.0) -> Optional[dict[str, Any]]:
    """Sync latest usage and balance from OpenRouter via Blockhost."""
    base = _internal_base()
    if not base or not settings.BLOCKHOST_INTERNAL_TOKEN:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{base}/api/internal/credits/sync-openrouter/{user_id}", headers=_headers())
        if resp.status_code == 200:
            data = resp.json()
            if "balance" in data:
                await _refresh_local_balance(user_id, data["balance"])
            return data
    except Exception as exc:
        logger.warning("Failed to sync OpenRouter usage with Blockhost: %s", exc)
    return None


async def settle_spend(
    *,
    user_id: uuid.UUID,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    idempotency_key: str,
    product: str = "trivia",
    queue_on_failure: bool = True,
) -> dict[str, Any]:
    """Settle one prompt's token spend with Blockhost.

    Returns {"settled": bool, "queued": bool, "balance": int | None}.
    Raises CreditSpendError on a 402 (balance exhausted) or 4xx that retrying
    cannot fix — the caller should surface that to the user.
    """
    base = _internal_base()
    payload = {
        "user_id": str(user_id),
        "model": model,
        "prompt_tokens": int(prompt_tokens),
        "completion_tokens": int(completion_tokens),
        "idempotency_key": idempotency_key,
        "product": product,
    }

    if not base or not settings.BLOCKHOST_INTERNAL_TOKEN:
        logger.warning("Credit settlement skipped: BLOCKHOST_API_URL/token not configured")
        return {"settled": False, "queued": False, "balance": None}

    status_code: Optional[int] = None
    try:
        async with httpx.AsyncClient(timeout=SPEND_TIMEOUT_SECONDS) as client:
            resp = await client.post(f"{base}/api/internal/credits/spend", json=payload, headers=_headers())
        status_code = resp.status_code
        if resp.status_code == 200:
            data = resp.json()
            balance = data.get("balance")
            await _refresh_local_balance(user_id, balance)
            return {"settled": True, "queued": False, "balance": balance}
    except httpx.RequestError as exc:
        logger.error("Blockhost credits unreachable at %s: %s", base, exc)
    except Exception:
        logger.exception("Unexpected credit settlement failure")

    if status_code is not None and status_code < 500:
        detail = "insufficient balance" if status_code == 402 else f"rejected ({status_code})"
        raise CreditSpendError(detail)

    if queue_on_failure:
        await _queue_pending_spend(
            user_id=user_id,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            idempotency_key=idempotency_key,
            product=product,
        )
    return {"settled": False, "queued": queue_on_failure, "balance": None}


async def _refresh_local_balance(user_id: uuid.UUID, balance: Any) -> None:
    """Keep the local credit-balance cache aligned with Blockhost's truth."""
    if balance is None:
        return
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                User.__table__.update()
                .where(User.id == user_id)
                .values(blockcoin_balance=int(balance))
            )
            await session.commit()
    except Exception:
        logger.exception("Failed to refresh local credit balance cache")


async def _queue_pending_spend(**kwargs: Any) -> None:
    try:
        async with AsyncSessionLocal() as session:
            exists = await session.execute(
                select(PendingCreditSpend.id).where(
                    PendingCreditSpend.idempotency_key == kwargs["idempotency_key"]
                )
            )
            if exists.scalar_one_or_none() is not None:
                return
            session.add(PendingCreditSpend(**kwargs))
            await session.commit()
    except Exception:
        logger.exception("Failed to queue pending credit spend")


async def retry_pending_spends() -> int:
    """Replay queued spends; returns the number settled."""
    base = _internal_base()
    if not base or not settings.BLOCKHOST_INTERNAL_TOKEN:
        return 0

    settled = 0
    try:
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(select(PendingCreditSpend).limit(100))).scalars().all()
    except Exception:
        logger.exception("Could not read pending credit spends")
        return 0

    for row in rows:
        payload = {
            "user_id": str(row.user_id),
            "model": row.model,
            "prompt_tokens": row.prompt_tokens,
            "completion_tokens": row.completion_tokens,
            "idempotency_key": row.idempotency_key,
            "product": row.product,
        }
        try:
            async with httpx.AsyncClient(timeout=SPEND_TIMEOUT_SECONDS) as client:
                resp = await client.post(f"{base}/api/internal/credits/spend", json=payload, headers=_headers())
        except httpx.RequestError:
            continue  # still down; try again next cycle
        if resp.status_code == 200:
            data = resp.json()
            await _refresh_local_balance(row.user_id, data.get("balance"))
            async with AsyncSessionLocal() as session:
                await session.execute(
                    delete(PendingCreditSpend).where(PendingCreditSpend.id == row.id)
                )
                await session.commit()
            settled += 1
        elif resp.status_code == 402:
            # Balance genuinely exhausted — dropping the row loses a few cents
            # but prevents a poisoned queue; the user is already blocked from
            # new prompts by the pre-flight check.
            logger.warning("Dropping pending spend %s: user balance exhausted", row.idempotency_key)
            async with AsyncSessionLocal() as session:
                await session.execute(
                    delete(PendingCreditSpend).where(PendingCreditSpend.id == row.id)
                )
                await session.commit()
    return settled


async def _pending_spend_retry_loop(interval_seconds: float = 60.0) -> None:
    import asyncio

    while True:
        try:
            n = await retry_pending_spends()
            if n:
                logger.info("Settled %d queued credit spend(s)", n)
        except Exception as e:
            logger.error("Error in pending credit spend retry loop: %s", e)
        await asyncio.sleep(interval_seconds)
