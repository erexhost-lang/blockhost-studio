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
        cookie_token = request.cookies.get("studio_token") or request.cookies.get("access_token")
        if cookie_token:
            auth = f"Bearer {cookie_token}"
        else:
            raise HTTPException(status_code=401, detail="Not authenticated")
    return {"Authorization": auth}


def _extract_error_detail(resp: httpx.Response, default: str) -> str:
    if not resp.content:
        return default
    try:
        data = resp.json()
        if isinstance(data, dict):
            return str(data.get("detail") or default)
    except Exception:
        pass
    return default


def _safe_json(resp: httpx.Response, default: Any = None) -> Any:
    try:
        return resp.json()
    except Exception:
        if default is not None:
            return default
        raise HTTPException(status_code=502, detail="Invalid response from billing service")


@router.get("/balance")
async def credits_balance(request: Request) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{_blockhost_base()}/api/credits/balance", headers=_auth_headers(request))
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Billing service unavailable")
    if resp.status_code >= 400:
        detail = _extract_error_detail(resp, "Failed to fetch balance")
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return _safe_json(resp)


@router.get("/packs")
async def credit_packs() -> list[dict[str, Any]]:
    """Pack catalog; works unauthenticated (price-id availability included)."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{_blockhost_base()}/api/credits/packs")
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Billing service unavailable")
    if resp.status_code >= 400:
        return []
    return _safe_json(resp, default=[])


@router.post("/checkout/{pack}")
async def credits_checkout(pack: str, request: Request) -> dict[str, str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{_blockhost_base()}/api/credits/checkout/{pack}",
                headers=_auth_headers(request),
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Billing service unavailable")
    if resp.status_code >= 400:
        detail = _extract_error_detail(resp, "Checkout failed")
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return _safe_json(resp)


@router.get("/openrouter-key")
async def credits_openrouter_key(request: Request) -> dict[str, Any]:
    """Proxy dedicated OpenRouter sub-key provisioning/retrieval from Blockhost."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{_blockhost_base()}/api/credits/openrouter-key",
                headers=_auth_headers(request),
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Billing service unavailable")
    if resp.status_code >= 400:
        detail = _extract_error_detail(resp, "Failed to fetch OpenRouter key")
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return _safe_json(resp)


@router.post("/sync-openrouter")
async def credits_sync_openrouter(request: Request) -> dict[str, Any]:
    """Proxy OpenRouter usage reconciliation to Blockhost."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{_blockhost_base()}/api/credits/sync-openrouter",
                headers=_auth_headers(request),
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Billing service unavailable")
    if resp.status_code >= 400:
        detail = _extract_error_detail(resp, "Failed to sync OpenRouter usage")
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return _safe_json(resp)

