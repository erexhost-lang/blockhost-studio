"""Credit endpoints proxied to Blockhost, which owns the balance.

The Studio backend's JWTs share Blockhost's secret and user UUIDs (unified identity), so
the incoming Authorization header authenticates the same user on Blockhost.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/credits", tags=["credits"])


def _blockhost_base() -> str:
    from backend.trivia.config import settings

    base = (settings.BLOCKHOST_API_URL or "").strip().rstrip("/")
    if not base:
        raise HTTPException(status_code=503, detail="Blockhost is not configured")
    return base


def _auth_headers(request: Request) -> dict[str, str]:
    auth = request.headers.get("Authorization") or ""
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"Authorization": auth}


@router.get("/balance")
async def credits_balance(request: Request) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{_blockhost_base()}/api/credits/balance", headers=_auth_headers(request))
    if resp.status_code >= 400:
        detail = resp.json().get("detail", "Failed to fetch balance") if resp.content else "Failed to fetch balance"
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return resp.json()


@router.get("/packs")
async def credit_packs() -> list[dict[str, Any]]:
    """Pack catalog; works unauthenticated (price-id availability included)."""
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{_blockhost_base()}/api/credits/packs")
    if resp.status_code >= 400:
        return []
    return resp.json()


@router.post("/checkout/{pack}")
async def credits_checkout(pack: str, request: Request) -> dict[str, str]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"{_blockhost_base()}/api/credits/checkout/{pack}",
            headers=_auth_headers(request),
        )
    if resp.status_code >= 400:
        detail = resp.json().get("detail", "Checkout failed") if resp.content else "Checkout failed"
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return resp.json()
