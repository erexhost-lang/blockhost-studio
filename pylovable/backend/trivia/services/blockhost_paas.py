"""Authenticated Blockhost PaaS client (apps, projects, databases).

All calls use the end-user Bearer token so ownership and billing gates
apply to the same identity as Blockhost Studio and the Blockhost CLI.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import httpx
from fastapi import HTTPException

from backend.trivia.config import settings

logger = logging.getLogger(__name__)


class BlockhostPaasError(Exception):
    def __init__(self, status_code: int, detail: Any):
        self.status_code = status_code
        self.detail = detail
        super().__init__(str(detail))


def _api_base() -> str:
    base = settings.blockhost_auth_base
    if not base:
        raise HTTPException(
            status_code=503,
            detail="Blockhost is not configured. Set BLOCKHOST_API_URL to enable deploy and managed databases.",
        )
    return base


async def blockhost_paas_request(
    method: str,
    path: str,
    *,
    token: str,
    json: dict | None = None,
    files: dict | None = None,
    data: dict | None = None,
    timeout: float = 30.0,
) -> dict[str, Any] | list[Any]:
    url = f"{_api_base()}{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": "BlockhostStudio-Paas/1.0",
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.request(
                method, url, json=json, files=files, data=data, headers=headers
            )
    except httpx.RequestError as exc:
        logger.error("Blockhost PaaS unreachable at %s: %s", url, exc)
        raise HTTPException(
            status_code=503,
            detail="Blockhost PaaS unavailable. Try again shortly.",
        ) from exc

    try:
        resp_data = resp.json() if resp.content else {}
    except Exception:
        resp_data = {"detail": resp.text}

    if resp.status_code >= 400:
        detail = resp_data.get("detail", resp_data) if isinstance(resp_data, dict) else resp_data
        raise BlockhostPaasError(resp.status_code, detail)

    return resp_data


def raise_paas_http(err: BlockhostPaasError) -> None:
    raise HTTPException(status_code=err.status_code, detail=err.detail)


async def ensure_blockhost_project(
    *,
    token: str,
    name: str,
    existing_id: Optional[str] = None,
) -> dict[str, Any]:
    """Return an owned Blockhost project, creating one if needed."""
    if existing_id:
        try:
            data = await blockhost_paas_request("GET", f"/api/projects/{existing_id}", token=token)
            if isinstance(data, dict) and data.get("id"):
                return data
        except BlockhostPaasError as err:
            if err.status_code not in (404, 401, 403):
                raise_paas_http(err)

    try:
        data = await blockhost_paas_request(
            "POST",
            "/api/projects",
            token=token,
            json={"name": (name or "trivia-app")[:128]},
        )
    except BlockhostPaasError as err:
        raise_paas_http(err)

    if not isinstance(data, dict) or not data.get("id"):
        raise HTTPException(status_code=502, detail="Blockhost returned an invalid project")
    return data


async def ensure_blockhost_app(
    *,
    token: str,
    name: str,
    blockhost_project_id: str,
    existing_deployment_id: Optional[str] = None,
    ram_limit_mb: int = 512,
    cpu_limit: float = 0.5,
    internal_port: int = 8000,
) -> dict[str, Any]:
    """Return an owned Blockhost app for the project, creating one if needed.

    Apps are created with ``source_type: "upload"`` and provisioned only after
    ``upload_app_source`` has transferred the workspace bundle and the caller
    triggers ``POST /api/apps/{id}/deploy``.
    """
    if existing_deployment_id:
        try:
            data = await blockhost_paas_request(
                "GET",
                f"/api/apps/{existing_deployment_id}",
                token=token,
            )
            if isinstance(data, dict) and data.get("id"):
                return data
        except BlockhostPaasError as err:
            if err.status_code not in (404, 401, 403):
                raise_paas_http(err)

    payload = {
        "name": (name or "trivia-app")[:100],
        "deployment_kind": "static_site",
        "source_type": "upload",
        "ram_limit_mb": ram_limit_mb,
        "cpu_limit": cpu_limit,
        "internal_port": internal_port or 80,
        "project_id": blockhost_project_id,
        "install_command": "npm install && npm run build",
        "start_command": "npx serve dist -p 80",
        "health_check_path": "/",
        "startup_timeout_seconds": 120,
    }
    try:
        data = await blockhost_paas_request("POST", "/api/apps", token=token, json=payload)
    except BlockhostPaasError as err:
        raise_paas_http(err)

    if not isinstance(data, dict) or not data.get("id"):
        raise HTTPException(status_code=502, detail="Blockhost returned an invalid deployment")
    return data


async def upload_app_source(
    *,
    token: str,
    deployment_id: str,
    bundle: bytes,
    filename: str = "source.tar.gz",
) -> dict[str, Any]:
    """Transfer the workspace bundle to Blockhost for the given deployment."""
    try:
        data = await blockhost_paas_request(
            "POST",
            f"/api/apps/{deployment_id}/source",
            token=token,
            files={"file": (filename, bundle, "application/gzip")},
            timeout=300.0,
        )
    except BlockhostPaasError as err:
        raise_paas_http(err)
    return data if isinstance(data, dict) else {"status": "uploaded"}


async def trigger_app_deploy(*, token: str, deployment_id: str) -> dict[str, Any]:
    """Kick off provisioning on Blockhost; returns immediately with state=building."""
    try:
        data = await blockhost_paas_request(
            "POST",
            f"/api/apps/{deployment_id}/deploy",
            token=token,
            timeout=60.0,
        )
    except BlockhostPaasError as err:
        raise_paas_http(err)
    return data if isinstance(data, dict) else {}


async def get_app_status(*, token: str, deployment_id: str) -> dict[str, Any]:
    """Fetch the deployment's live state from Blockhost (state, url, error)."""
    try:
        data = await blockhost_paas_request(
            "GET",
            f"/api/apps/{deployment_id}",
            token=token,
        )
    except BlockhostPaasError as err:
        raise_paas_http(err)
    return data if isinstance(data, dict) else {}


async def provision_postgres(
    *,
    token: str,
    blockhost_project_id: str,
    name: str,
    ram_limit_mb: int = 512,
    cpu_limit: float = 0.5,
    storage_limit_mb: int = 1024,
) -> dict[str, Any]:
    payload = {
        "name": (name or "trivia-db")[:100],
        "engine": "postgresql",
        "version": "16",
        "ram_limit_mb": ram_limit_mb,
        "cpu_limit": cpu_limit,
        "storage_limit_mb": storage_limit_mb,
        "project_id": blockhost_project_id,
    }
    try:
        data = await blockhost_paas_request("POST", "/api/databases", token=token, json=payload)
    except BlockhostPaasError as err:
        raise_paas_http(err)

    if not isinstance(data, dict):
        raise HTTPException(status_code=502, detail="Blockhost returned an invalid database")
    return data


async def connect_database_to_app(
    *,
    token: str,
    blockhost_project_id: str,
    database_id: str,
    app_id: str,
) -> dict[str, Any]:
    try:
        data = await blockhost_paas_request(
            "POST",
            f"/api/projects/{blockhost_project_id}/connect-database",
            token=token,
            json={"database_id": database_id, "app_id": app_id},
        )
    except BlockhostPaasError as err:
        raise_paas_http(err)
    return data if isinstance(data, dict) else {"status": "ok"}
