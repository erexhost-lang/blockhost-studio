from fastapi import APIRouter, Depends, HTTPException, Query, status, File, UploadFile, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from typing import List, Optional
from pathlib import Path
from pydantic import BaseModel
import fnmatch
import ipaddress
import socket
import uuid
import os
import ast
import shutil
import asyncio
from urllib.parse import urlsplit

from backend.trivia.deps import get_db, get_current_user, oauth2_scheme, _extract_token
from backend.trivia.db.models import Project, User, Version
from backend.trivia.schemas.projects import (
    ProjectCreate, ProjectResponse, FileItem, FileContentResponse, FileUpdateRequest, VersionResponse
)
from backend.trivia.sandbox.manager import sandbox_manager, SandboxUnavailableError
from backend.trivia.config import settings
from backend.trivia.services.blockhost_paas import (
    ensure_blockhost_project,
    ensure_blockhost_app,
    upload_app_source,
    trigger_app_deploy,
    get_app_status,
    provision_postgres,
    connect_database_to_app,
    studio_sqlite_request,
)
from backend.trivia.services.bundler import create_workspace_bundle
from backend.trivia.services.snapshot_store import snapshot_store
from backend.trivia.services.preview_tokens import create_preview_token
from backend.trivia.services.workspace_files import is_ignored_dir, is_ignored_file

router = APIRouter(prefix="/projects")


def compute_workspace_tree_hash(workspace_dir: Path) -> str:
    """Compute deterministic SHA-256 hash of non-ignored files in workspace."""
    import hashlib
    workspace_dir = workspace_dir.resolve()
    if not workspace_dir.exists() or not workspace_dir.is_dir():
        return ""

    hasher = hashlib.sha256()
    file_entries = []
    ignored_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", ".blockhost", ".next", "dist", ".pytest_cache"}

    for root, dirs, files in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d not in ignored_dirs and not is_ignored_dir(d)]
        for f in sorted(files):
            if is_ignored_file(f) or f in {".DS_Store", "Thumbs.db"} or f.endswith((".pyc", ".pyo")):
                continue
            full_path = Path(root) / f
            rel_path = full_path.relative_to(workspace_dir).as_posix()
            file_entries.append((rel_path, full_path))

    for rel_path, full_path in sorted(file_entries, key=lambda x: x[0]):
        hasher.update(rel_path.encode("utf-8"))
        try:
            hasher.update(full_path.read_bytes())
        except OSError:
            pass

    return hasher.hexdigest()

def _safe_resolve_path(workspace_path: str, rel_path: str) -> Path:
    base = Path(workspace_path).resolve()
    target = (base / rel_path).resolve()
    if not target.is_relative_to(base):
        raise HTTPException(status_code=403, detail="Access denied: path outside workspace")
    return target

@router.get("", response_model=List[ProjectResponse])
@router.get("/", response_model=List[ProjectResponse])
async def get_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = select(Project).where(Project.owner_id == current_user.id)
    result = await db.execute(query)
    projects = result.scalars().all()
    return projects

@router.post("", response_model=ProjectResponse)
@router.post("/", response_model=ProjectResponse)
async def create_project(
    project_in: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Tenant cap: every project can auto-start a memory-limited sandbox
    # container (even on a plain GET), so an uncapped owner could otherwise
    # exhaust the host by creating and touching thousands of projects.
    owned_count = await db.scalar(
        select(func.count()).select_from(Project).where(Project.owner_id == current_user.id)
    )
    if owned_count is not None and owned_count >= settings.MAX_PROJECTS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Project limit reached ({settings.MAX_PROJECTS_PER_USER}). Delete unused projects first.",
        )

    # 1. Create DB entry
    db_project = Project(
        owner_id=current_user.id,
        name=project_in.name,
        description=project_in.description,
        status="initializing"
    )
    db.add(db_project)
    await db.commit()
    await db.refresh(db_project)

    # 2. Init Workspace
    try:
        workspace_path = sandbox_manager.init_workspace(str(db_project.id))
        db_project.workspace_path = workspace_path
        
        # 3. Start Sandbox
        port, pid = sandbox_manager.start_sandbox(str(db_project.id))
        db_project.sandbox_port = port
        db_project.sandbox_pid = pid
        db_project.status = "running"
        
        await db.commit()
        await db.refresh(db_project)
    except SandboxUnavailableError as e:
        db_project.status = "failed"
        await db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        db_project.status = "failed"
        await db.commit()
        raise HTTPException(status_code=500, detail=str(e))

    return db_project

def _is_process_alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # If sandbox is offline (e.g. dev server restarted), auto-launch it!
    if project.workspace_path and os.path.exists(project.workspace_path):
        if not sandbox_manager.is_sandbox_running(str(project.id), project.sandbox_pid):
            try:
                port, pid = sandbox_manager.start_sandbox(str(project.id))
                project.sandbox_port = port
                project.sandbox_pid = pid
                project.status = "running"
                await db.commit()
                await db.refresh(project)
            except Exception:
                pass
        
    return project

@router.post("/{project_id}/preview-token")
async def mint_preview_token(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mint a short-lived preview bootstrap token (owner-only).

    The editor appends it to the preview iframe URL (?pt=...) where the
    dedicated preview origin exchanges it for an HttpOnly cookie. Tokens are
    bound to the project and expire in PREVIEW_TOKEN_EXPIRE_SECONDS.
    """
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    token = create_preview_token(project_id, current_user.id)
    return {
        "token": token,
        "expires_in": settings.PREVIEW_TOKEN_EXPIRE_SECONDS,
        "preview_origin": settings.preview_public_origin,
    }

@router.get("/{project_id}/files", response_model=List[FileItem])
async def get_project_files(
    project_id: uuid.UUID,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lists workspace files for the file explorer."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path or not os.path.exists(project.workspace_path):
        raise HTTPException(status_code=404, detail="Project workspace not found")

    base = Path(project.workspace_path)
    response.headers["X-BlockHost-Tree-Hash"] = compute_workspace_tree_hash(base)

    def _build_tree(cur_dir: Path, rel_prefix: str = "", depth: int = 0) -> List[FileItem]:
        items: List[FileItem] = []
        try:
            entries = sorted(cur_dir.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
            for entry in entries:
                skip = is_ignored_dir(entry.name) if entry.is_dir() else is_ignored_file(entry.name)
                if skip:
                    continue
                rel_path = os.path.normpath(os.path.join(rel_prefix, entry.name)) if rel_prefix else entry.name
                if entry.is_dir():
                    items.append(FileItem(
                        path=rel_path,
                        name=entry.name,
                        is_dir=True,
                        depth=depth
                    ))
                    items.extend(_build_tree(entry, rel_path, depth + 1))
                elif entry.is_file() and not entry.name.endswith(".pyc"):
                    items.append(FileItem(
                        path=rel_path,
                        name=entry.name,
                        is_dir=False,
                        size=entry.stat().st_size,
                        depth=depth
                    ))
        except Exception:
            pass
        return items

    return _build_tree(base)

@router.get("/{project_id}/files/content", response_model=FileContentResponse)
async def get_file_content(
    project_id: uuid.UUID,
    path: str = Query(..., description="Relative path of the file"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieve content of a specific workspace file."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found")

    target = _safe_resolve_path(project.workspace_path, path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"File '{path}' does not exist")

    content = target.read_text(encoding="utf-8", errors="replace")
    return FileContentResponse(path=path, content=content)

@router.put("/{project_id}/files/content")
async def update_file_content(
    project_id: uuid.UUID,
    payload: FileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Updates file content from the code editor."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found")

    target = _safe_resolve_path(project.workspace_path, payload.path)
    
    # Syntax check if Python file
    if payload.path.endswith(".py"):
        try:
            ast.parse(payload.content)
        except SyntaxError as e:
            raise HTTPException(status_code=400, detail=f"Python Syntax Error on line {e.lineno}: {e.msg}")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")
    return {"status": "saved", "path": payload.path}

@router.get("/{project_id}/versions", response_model=List[VersionResponse])
async def get_project_versions(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieve version history snapshots for the project."""
    project_query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(project_query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    versions_query = (
        select(Version)
        .where(Version.project_id == project_id)
        .order_by(Version.created_at.desc())
    )
    result = await db.execute(versions_query)
    return result.scalars().all()

@router.post("/{project_id}/versions/{version_id}/rollback")
async def rollback_project_version(
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Rolls back the project workspace to a previous version checkpoint."""
    project_query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(project_query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found")

    version_query = select(Version).where(Version.id == version_id, Version.project_id == project_id)
    version = (await db.execute(version_query)).scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")

    # Restore snapshot: blob rows come from the snapshot store; legacy rows
    # (inline JSON payload) restore from the dict. Both delete files added
    # after the checkpoint so rollback is an exact restore.
    if version.blob_hash:
        snapshot_store.restore(str(project_id), version.blob_hash, project.workspace_path)
    else:
        snapshot_store.restore_from_dict(project.workspace_path, version.snapshot or {})

    # Restart sandbox
    port, pid = sandbox_manager.restart_sandbox(str(project_id), project.sandbox_pid)
    project.sandbox_port = port
    project.sandbox_pid = pid
    await db.commit()

    return {"status": "rolled_back", "sandbox_port": port}

@router.delete("/{project_id}")
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    # Stop sandbox container / process
    sandbox_manager.stop_sandbox(project_id=str(project.id), pid=project.sandbox_pid)
        
    # Delete workspace folder
    if project.workspace_path and os.path.exists(project.workspace_path):
        shutil.rmtree(project.workspace_path)
        
    await db.delete(project)
    await db.commit()
    
    return {"status": "deleted"}

@router.post("/{project_id}/deploy")
async def deploy_to_blockhost(
    project_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Bundles the project workspace and deploys it to Blockhost PaaS under the caller's account."""
    token = _extract_token(request, bearer_token)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token required")
    import re
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path or not os.path.exists(project.workspace_path):
        raise HTTPException(status_code=404, detail="Project workspace not found")

    # Enforce 2-minute cooldown between deployments to prevent abuse
    from backend.trivia.services.rate_limit import check_cooldown
    check_cooldown(f"deploy:{project.id}", cooldown_seconds=120)

    if not settings.blockhost_auth_base:
        raise HTTPException(
            status_code=503,
            detail="Blockhost is not configured. Set BLOCKHOST_API_URL to deploy.",
        )

    # Anti-phishing Brand & System Slugs Blacklist
    reserved_slugs = {
        "admin", "administrator", "api", "auth", "login", "signin", "signup",
        "billing", "payment", "checkout", "dashboard", "portal", "secure",
        "verification", "verify", "support", "help", "root", "system", "status",
        "mail", "email", "smtp", "pop", "imap", "account", "settings", "profile",
        "paypal", "stripe", "square", "venmo", "chase", "bankofamerica",
        "wellsfargo", "citibank", "revolut", "wise", "apple", "google", "microsoft",
        "amazon", "meta", "coinbase", "binance", "metamask", "ledger"
    }

    # Generate sanitized slug for domain
    raw_name = project.name.lower().strip()
    raw_slug = re.sub(r"[^a-z0-9\-]+", "-", raw_name).strip("-") or str(project.id)[:8]
    short_hash = str(project.id).replace("-", "")[:6]

    # Prepend safety prefix if attempting to spoof reserved brand or system keyword
    slug_parts = raw_slug.split("-")
    if any(r in slug_parts for r in reserved_slugs) or raw_slug in reserved_slugs:
        slug = f"app-{short_hash}-{raw_slug}"[:55]
    else:
        slug = raw_slug[:55]

    base_domain = os.getenv("BLOCKHOST_BASE_DOMAIN", "blockhost.nx.kg")
    subdomain = f"{slug}.{base_domain}"

    # Ensure blockhost.toml exists (written before bundling so it ships in the archive)
    blockhost_toml = Path(project.workspace_path) / "blockhost.toml"
    if not blockhost_toml.exists():
        blockhost_toml.write_text(f"""[project]
name = "{slug}"
framework = "react"
build_command = "npm run build"
publish_dir = "dist"

[env]
PORT = 8000
NODE_VERSION = "20"

[routing]
domain = "{subdomain}"

[resources]
plan = "shared"
memory = "512MB"
cpu = 1.0

[deploy]
target = "blockhost"
""")

    # Bundle the actual workspace — without this the PaaS has nothing to run.
    try:
        bundle, file_count, bundle_size = create_workspace_bundle(Path(project.workspace_path))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    bh_project = await ensure_blockhost_project(
        token=token,
        name=project.name or slug,
        existing_id=project.blockhost_project_id,
    )
    bh_project_id = str(bh_project["id"])

    dep = await ensure_blockhost_app(
        token=token,
        name=slug,
        blockhost_project_id=bh_project_id,
        existing_deployment_id=project.blockhost_deployment_id,
    )
    deployment_id = str(dep["id"])

    await upload_app_source(token=token, deployment_id=deployment_id, bundle=bundle)
    dep = await trigger_app_deploy(token=token, deployment_id=deployment_id)

    project.blockhost_project_id = bh_project_id
    project.blockhost_deployment_id = deployment_id
    project.status = "deployed"
    await db.commit()

    public_url = dep.get("public_url") or f"https://{subdomain}"
    default_domain = dep.get("default_domain") or subdomain

    return {
        "status": "building",
        "deployment_id": deployment_id,
        "blockhost_project_id": bh_project_id,
        "blockhost_deployment_id": deployment_id,
        "subdomain": default_domain,
        "url": public_url if str(public_url).startswith("http") else f"https://{public_url}",
        "live_url": f"http://127.0.0.1:{project.sandbox_port}" if project.sandbox_port else public_url,
        "framework": "react",
        "provider": "Blockhost PaaS",
        "state": dep.get("state") or "building",
        "files_uploaded": file_count,
        "bundle_bytes": bundle_size,
        "owner_id": str(current_user.id),
        "cooldown_remaining": 120,
    }


@router.get("/{project_id}/deployment-status")
async def get_project_deployment_status(
    project_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Live Blockhost build/run state for the project's app — polled by the studio UI."""
    token = _extract_token(request, bearer_token)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token required")
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not project.blockhost_deployment_id:
        return {
            "deployment_id": None,
            "state": "not_deployed",
            "error_message": None,
            "url": None,
            "updated_at": None,
        }

    data = await get_app_status(token=token, deployment_id=str(project.blockhost_deployment_id))
    state = data.get("state")
    public_url = data.get("public_url")
    if not public_url and state == "running":
        public_url = data.get("default_domain")
    if public_url and not str(public_url).startswith("http"):
        public_url = f"http://{public_url}" if ":" in str(public_url) else f"https://{public_url}"

    from backend.trivia.services.rate_limit import get_cooldown_remaining
    cooldown_rem = data.get("cooldown_remaining") or get_cooldown_remaining(f"deploy:{project.id}")

    return {
        "deployment_id": str(project.blockhost_deployment_id),
        "state": state,
        "error_message": data.get("error_message"),
        "url": public_url,
        "updated_at": data.get("updated_at"),
        "cooldown_remaining": cooldown_rem,
    }


@router.post("/{project_id}/sync")
async def sync_project_bundle(
    project_id: uuid.UUID,
    request: Request,
    bundle: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Receives and unpacks a .tar.gz source bundle from Tiaga CLI into project workspace."""
    import io
    import tarfile

    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found")

    target_dir = Path(project.workspace_path).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    # Optimistic locking against workspace divergence
    client_base_hash = request.headers.get("X-BlockHost-Base-Hash")
    force_sync = request.query_params.get("force", "false").lower() == "true"
    current_tree_hash = compute_workspace_tree_hash(target_dir)

    if not force_sync and client_base_hash and current_tree_hash and client_base_hash != current_tree_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "Workspace diverged",
                "message": (
                    "This project was modified in BlockHost Studio since your last pull. "
                    "Run 'bh pull' first or use 'bh deploy --force' to overwrite."
                ),
                "remote_tree_hash": current_tree_hash,
                "client_base_hash": client_base_hash,
            },
        )

    # Size cap: read at most the allowed bundle size + 1 byte so an oversized
    # (or gzip-bomb) upload can't buffer itself into the backend's memory.
    max_bytes = settings.MAX_SYNC_BUNDLE_MB * 1024 * 1024
    contents = await bundle.read(max_bytes + 1)
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Bundle exceeds the {settings.MAX_SYNC_BUNDLE_MB} MB limit",
        )
    extracted_count = 0
    total_uncompressed_bytes = 0
    max_bundle_files = 10000
    max_uncompressed_bytes = max(settings.MAX_SYNC_BUNDLE_MB * 4, 500) * 1024 * 1024

    with tarfile.open(fileobj=io.BytesIO(contents), mode="r:gz") as tar:
        for member in tar.getmembers():
            extracted_count += 1
            if extracted_count > max_bundle_files:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"Bundle exceeds maximum file count limit ({max_bundle_files} files)",
                )

            total_uncompressed_bytes += member.size
            if total_uncompressed_bytes > max_uncompressed_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"Decompressed bundle exceeds limit ({max_uncompressed_bytes // (1024 * 1024)} MB)",
                )

            # Security check 1: prevent path traversal and absolute path injection
            norm_name = member.name.replace("\\", "/")
            if norm_name.startswith(("/", "\\")) or ".." in Path(norm_name).parts:
                continue

            # Security check 2: reject symlinks and hardlinks in project bundles
            if member.issym() or member.islnk():
                raise HTTPException(
                    status_code=400,
                    detail="Symbolic and hard links are not allowed in project bundles",
                )

            member_path = (target_dir / member.name).resolve()
            if not member_path.is_relative_to(target_dir):
                continue

            try:
                tar.extract(member, path=target_dir, filter="data" if hasattr(tarfile, "data_filter") else None)
            except Exception:
                pass

    # Restart sandbox if running so new files take effect
    if project.sandbox_pid and sandbox_manager.is_sandbox_running(str(project.id), project.sandbox_pid):
        try:
            sandbox_manager.stop_sandbox(str(project.id), project.sandbox_pid)
            port, pid = sandbox_manager.start_sandbox(str(project.id))
            project.sandbox_port = port
            project.sandbox_pid = pid
            await db.commit()
        except Exception:
            pass

    new_tree_hash = compute_workspace_tree_hash(target_dir)

    return {
        "status": "synced",
        "project_id": str(project.id),
        "files_extracted": extracted_count,
        "sandbox_port": project.sandbox_port,
        "current_tree_hash": new_tree_hash,
    }


@router.get("/{project_id}/logs")
async def get_project_logs(
    project_id: uuid.UUID,
    lines: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve runtime execution logs for this project sandbox."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    raw_logs = sandbox_manager.get_sandbox_logs(str(project.id), max_lines=lines)
    log_lines = raw_logs.splitlines() if raw_logs else []
    return {
        "project_id": str(project.id),
        "logs": raw_logs,
        "lines": log_lines,
        "raw": raw_logs,
    }


class GitHubPushRequest(BaseModel):
    github_token: str
    repo_name: Optional[str] = None
    commit_message: Optional[str] = "Update from Blockhost Studio"
    private: bool = True


@router.post("/{project_id}/github/push")
async def push_to_github(
    project_id: uuid.UUID,
    payload: GitHubPushRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Pushes project workspace directly to GitHub repository via GitHub REST API."""
    import re
    import base64
    import httpx

    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found")

    workspace = Path(project.workspace_path).resolve()
    if not workspace.exists():
        raise HTTPException(status_code=404, detail="Workspace directory does not exist")

    clean_token = payload.github_token.strip()
    headers = {
        "Authorization": f"Bearer {clean_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "BlockhostStudio/1.0",
    }

    # Determine target repo name
    repo_name = payload.repo_name
    if not repo_name:
        repo_name = re.sub(r"[^a-zA-Z0-9_\-]+", "-", project.name.lower()).strip("-") or f"trivia-{str(project_id)[:8]}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Fetch authenticated user profile to get username
        user_res = await client.get("https://api.github.com/user", headers=headers)
        if user_res.status_code != 200:
            raise HTTPException(status_code=400, detail="Invalid GitHub token or authentication failed")
        gh_user = user_res.json().get("login")

        # 2. Check if repo exists or create it
        repo_check = await client.get(f"https://api.github.com/repos/{gh_user}/{repo_name}", headers=headers)
        if repo_check.status_code == 404:
            create_res = await client.post(
                "https://api.github.com/user/repos",
                headers=headers,
                json={"name": repo_name, "private": payload.private, "auto_init": True},
            )
            if create_res.status_code not in (200, 201):
                raise HTTPException(status_code=create_res.status_code, detail=f"Failed to create repo: {create_res.text}")
            await asyncio.sleep(1.0)

        # 3. Read files in workspace
        tree_items = []

        for root, dirs, files in os.walk(workspace):
            dirs[:] = [d for d in dirs if not is_ignored_dir(d)]
            for f in files:
                if is_ignored_file(f):
                    continue
                file_abs = Path(root) / f
                if file_abs.stat().st_size > 5 * 1024 * 1024:
                    continue
                rel_path = str(file_abs.relative_to(workspace)).replace("\\", "/")
                
                try:
                    content_str = file_abs.read_text(encoding="utf-8")
                    tree_items.append({
                        "path": rel_path,
                        "mode": "100644",
                        "type": "blob",
                        "content": content_str,
                    })
                except UnicodeDecodeError:
                    raw_bytes = file_abs.read_bytes()
                    blob_res = await client.post(
                        f"https://api.github.com/repos/{gh_user}/{repo_name}/git/blobs",
                        headers=headers,
                        json={"content": base64.b64encode(raw_bytes).decode("ascii"), "encoding": "base64"},
                    )
                    if blob_res.status_code in (200, 201):
                        tree_items.append({
                            "path": rel_path,
                            "mode": "100644",
                            "type": "blob",
                            "sha": blob_res.json()["sha"],
                        })

        if not tree_items:
            raise HTTPException(status_code=400, detail="No files found in workspace to commit")

        # 4. Get default branch ref
        ref_res = await client.get(f"https://api.github.com/repos/{gh_user}/{repo_name}/git/ref/heads/main", headers=headers)
        branch = "main"
        if ref_res.status_code == 404:
            ref_res = await client.get(f"https://api.github.com/repos/{gh_user}/{repo_name}/git/ref/heads/master", headers=headers)
            branch = "master" if ref_res.status_code == 200 else "main"

        parent_commit = None
        base_tree = None
        if ref_res.status_code == 200:
            parent_commit = ref_res.json()["object"]["sha"]
            commit_res = await client.get(f"https://api.github.com/repos/{gh_user}/{repo_name}/git/commits/{parent_commit}", headers=headers)
            if commit_res.status_code == 200:
                base_tree = commit_res.json()["tree"]["sha"]

        # 5. Create new tree
        tree_payload = {"tree": tree_items}
        if base_tree:
            tree_payload["base_tree"] = base_tree
        tree_res = await client.post(
            f"https://api.github.com/repos/{gh_user}/{repo_name}/git/trees",
            headers=headers,
            json=tree_payload,
        )
        if tree_res.status_code not in (200, 201):
            raise HTTPException(status_code=tree_res.status_code, detail=f"Failed to create git tree: {tree_res.text}")
        new_tree_sha = tree_res.json()["sha"]

        # 6. Create commit
        commit_payload = {
            "message": payload.commit_message or "Update from Blockhost Studio",
            "tree": new_tree_sha,
            "parents": [parent_commit] if parent_commit else [],
        }
        new_commit_res = await client.post(
            f"https://api.github.com/repos/{gh_user}/{repo_name}/git/commits",
            headers=headers,
            json=commit_payload,
        )
        if new_commit_res.status_code not in (200, 201):
            raise HTTPException(status_code=new_commit_res.status_code, detail=f"Failed to create commit: {new_commit_res.text}")
        new_commit_sha = new_commit_res.json()["sha"]

        # 7. Update branch ref
        if parent_commit:
            await client.patch(
                f"https://api.github.com/repos/{gh_user}/{repo_name}/git/refs/heads/{branch}",
                headers=headers,
                json={"sha": new_commit_sha, "force": True},
            )
        else:
            await client.post(
                f"https://api.github.com/repos/{gh_user}/{repo_name}/git/refs",
                headers=headers,
                json={"ref": f"refs/heads/{branch}", "sha": new_commit_sha},
            )

        repo_url = f"https://github.com/{gh_user}/{repo_name}"
        return {
            "status": "success",
            "repo_url": repo_url,
            "branch": branch,
            "commit_sha": new_commit_sha,
            "files_pushed": len(tree_items),
        }


# ---------------------------------------------------------------------------
# Universal Visual Database Studio & Blockhost Managed PostgreSQL Endpoints
# ---------------------------------------------------------------------------

def _db_host_is_private(host: str) -> bool:
    """True when *host* resolves only to loopback/private/link-local IPs.

    The console endpoint connects from the Studio backend (which sits on every
    docker network), so an owner-supplied DATABASE_URL pointing at private
    space would turn it into an internal-network probe. Resolution (not just
    textual) checks close the DNS-name-that-resolves-internally bypass; a
    determined rebinder can still race the two lookups, which is acceptable
    for an owner-only console.
    """
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return True  # unresolvable — nothing can connect anyway; fail closed
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return True
    return False


def _check_host_allowed(hostname: Optional[str]) -> None:
    host = (hostname or "").strip().lower()
    if not host:
        raise HTTPException(status_code=400, detail="Invalid database URL: missing hostname")

    if settings.DB_STUDIO_ALLOWED_HOSTS:
        for pattern in settings.DB_STUDIO_ALLOWED_HOSTS.split(","):
            pattern = pattern.strip().lower()
            if pattern and fnmatch.fnmatch(host, pattern):
                return

    if host == "localhost" or _db_host_is_private(host):
        if not settings.DB_STUDIO_ALLOW_PRIVATE_HOSTS:
            raise HTTPException(
                status_code=400,
                detail="Database host is not allowed for the SQL console",
            )


def _validate_db_target(raw_url: str, workspace_path: Optional[Path | str] = None) -> None:
    """Reject owner-supplied DATABASE_URLs that escape the project's blast radius.

    The URL comes from the workspace .env, which the owner can write freely,
    so it must not reach the Studio platform's own database (file or network)
    or private infrastructure. Blockhost-managed hosts can be re-enabled via
    DB_STUDIO_ALLOWED_HOSTS patterns.
    """
    url = (raw_url or "").strip()
    if not url:
        return

    try:
        parsed = urlsplit(url)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid database URL")

    base_scheme = (parsed.scheme or "").lower().split("+", 1)[0]
    if base_scheme == "sqlite":
        if ":memory:" in url.lower():
            return
        if workspace_path is not None:
            workspace = Path(workspace_path).resolve()
            lower_url = url.lower()
            idx = lower_url.find(":///")
            path_part = url[idx + 4:] if idx != -1 else url.split(":", 1)[-1]
            p = Path(path_part)
            if not p.is_absolute():
                p = workspace / p
            if not p.resolve().is_relative_to(workspace):
                raise HTTPException(
                    status_code=400,
                    detail="SQLite database paths must stay inside the project workspace",
                )
        return

    if base_scheme not in {"postgres", "postgresql", "mysql", "mariadb", "mongodb", "redis"}:
        raise HTTPException(status_code=400, detail="Unsupported database URL scheme")

    _check_host_allowed(parsed.hostname)


def _sqlite_authorizer(action, arg1, arg2, dbname, source):
    import sqlite3
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _create_project_db_engine(info: dict):
    from sqlalchemy import create_engine, event
    connect_args = {"connect_timeout": 3} if info["dialect"] == "postgresql" else {}
    engine = create_engine(info["normalized_url"], connect_args=connect_args)
    if info["dialect"] == "sqlite" or info["normalized_url"].lower().startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_authorizer(dbapi_conn, _connection_record):
            if hasattr(dbapi_conn, "set_authorizer"):
                dbapi_conn.set_authorizer(_sqlite_authorizer)
    return engine


def _get_project_db_info(workspace_path: str) -> dict:
    env_file = Path(workspace_path) / ".env"
    raw_url = None
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("DATABASE_URL="):
                raw_url = line.split("=", 1)[1].strip().strip('"').strip("'")
                break

    if not raw_url:
        sqlite_file = (Path(workspace_path) / "db.sqlite3").resolve()
        raw_url = f"sqlite:///{sqlite_file}"
        dialect = "sqlite"
        display_target = "db.sqlite3 (Local Dev)"
    else:
        lower_raw = raw_url.lower()
        if lower_raw.startswith(("postgres://", "postgresql://", "postgresql+")):
            dialect = "postgresql"
            import re
            m = re.search(r"@([^:/]+)(?::(\d+))?/([^?]+)", raw_url)
            if m:
                host, port, db_name = m.group(1), m.group(2) or "5432", m.group(3)
                display_target = f"PostgreSQL ({host}:{port}/{db_name})"
            else:
                display_target = "PostgreSQL"
        elif lower_raw.startswith("sqlite:///"):
            dialect = "sqlite"
            rel_path = raw_url[len("sqlite:///"):]
            if not rel_path.startswith("/"):
                raw_url = f"sqlite:///{(Path(workspace_path) / rel_path).resolve()}"
            display_target = "SQLite"
        else:
            dialect = "unknown"
            display_target = raw_url.split(":")[0]

    normalized_url = raw_url
    lower_norm = raw_url.lower()
    if lower_norm.startswith("postgres://"):
        normalized_url = "postgresql+psycopg://" + raw_url[len("postgres://"):]
    elif lower_norm.startswith("postgresql://"):
        normalized_url = "postgresql+psycopg://" + raw_url[len("postgresql://"):]

    # Security gate: the .env this URL came from is owner-writable, so make
    # sure it cannot point the console at the platform DB or internal hosts.
    _validate_db_target(raw_url, workspace_path)

    return {
        "raw_url": raw_url,
        "normalized_url": normalized_url,
        "dialect": dialect,
        "display_target": display_target,
    }


@router.get("/{project_id}/database/info")
async def get_database_info(
    project_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Returns metadata and health of the active project database (PostgreSQL or SQLite)."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project workspace not found")

    if project.blockhost_deployment_id:
        token = _extract_token(request, bearer_token)
        if not token:
            raise HTTPException(status_code=401, detail="Authentication token required")
        data = await studio_sqlite_request(token=token, deployment_id=project.blockhost_deployment_id, operation="info")
        return {**data, "is_blockhost_managed": True, "error": None}

    info = _get_project_db_info(project.workspace_path)
    from sqlalchemy import inspect
    is_connected = False
    table_count = 0
    error_msg = None
    try:
        engine = _create_project_db_engine(info)
        inspector = inspect(engine)
        tables = [t for t in inspector.get_table_names() if not t.startswith("sqlite_")]
        table_count = len(tables)
        is_connected = True
        engine.dispose()
    except Exception as e:
        error_msg = str(e)

    is_blockhost_managed = any(k in info["raw_url"] for k in ["internal", "blockhost", "db-"])

    return {
        "dialect": info["dialect"],
        "display_target": info["display_target"],
        "is_connected": is_connected,
        "table_count": table_count,
        "is_blockhost_managed": is_blockhost_managed,
        "error": error_msg,
    }


@router.get("/{project_id}/database/tables")
async def get_database_tables(
    project_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Introspects tables, columns, primary keys, and row counts across PostgreSQL or SQLite."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project workspace not found")

    if project.blockhost_deployment_id:
        token = _extract_token(request, bearer_token)
        if not token:
            raise HTTPException(status_code=401, detail="Authentication token required")
        return await studio_sqlite_request(token=token, deployment_id=project.blockhost_deployment_id, operation="tables")

    info = _get_project_db_info(project.workspace_path)
    from sqlalchemy import inspect, text
    engine = _create_project_db_engine(info)
    try:
        inspector = inspect(engine)
        table_names = [t for t in inspector.get_table_names() if not t.startswith("sqlite_")]
        tables_meta = []
        with engine.connect() as conn:
            for t_name in table_names:
                try:
                    columns = inspector.get_columns(t_name)
                    col_info = [
                        {
                            "name": c["name"],
                            "type": str(c["type"]),
                            "nullable": c.get("nullable", True),
                            "primary_key": bool(c.get("primary_key", 0)),
                        }
                        for c in columns
                    ]
                    safe_t = t_name.replace('"', '""')
                    cnt = conn.execute(text(f'SELECT COUNT(*) FROM "{safe_t}"')).scalar() or 0
                    tables_meta.append({
                        "name": t_name,
                        "columns": col_info,
                        "row_count": cnt,
                    })
                except Exception as ex:
                    tables_meta.append({
                        "name": t_name,
                        "columns": [],
                        "row_count": 0,
                        "error": str(ex),
                    })
        return {"tables": tables_meta, "dialect": info["dialect"]}
    finally:
        engine.dispose()


@router.get("/{project_id}/database/tables/{table_name}")
async def get_table_data(
    project_id: uuid.UUID,
    table_name: str,
    request: Request,
    limit: int = 50,
    offset: int = 0,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Retrieves paginated table records with column definitions."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project workspace not found")

    if project.blockhost_deployment_id:
        token = _extract_token(request, bearer_token)
        if not token:
            raise HTTPException(status_code=401, detail="Authentication token required")
        from urllib.parse import quote
        return await studio_sqlite_request(token=token, deployment_id=project.blockhost_deployment_id, operation=f"tables/{quote(table_name, safe='')}", query=f"?limit={min(max(limit, 1), 200)}&offset={max(offset, 0)}")

    limit = min(max(1, limit), 200)
    offset = max(0, offset)

    info = _get_project_db_info(project.workspace_path)
    from sqlalchemy import inspect, text
    engine = _create_project_db_engine(info)
    try:
        inspector = inspect(engine)
        if table_name not in inspector.get_table_names():
            raise HTTPException(status_code=404, detail="Table not found")

        safe_table = table_name.replace('"', '""')
        columns = [c["name"] for c in inspector.get_columns(table_name)]
        with engine.connect() as conn:
            total_count = conn.execute(text(f'SELECT COUNT(*) FROM "{safe_table}"')).scalar() or 0
            
            stmt = text(f'SELECT * FROM "{safe_table}" LIMIT :limit OFFSET :offset')
            rows_res = conn.execute(stmt, {"limit": limit, "offset": offset})
            rows = []
            for r in rows_res.mappings():
                row_dict = {}
                for k, v in r.items():
                    if hasattr(v, "isoformat"):
                        row_dict[k] = v.isoformat()
                    else:
                        row_dict[k] = v
                rows.append(row_dict)

            return {
                "table": table_name,
                "columns": columns,
                "rows": rows,
                "total": total_count,
                "limit": limit,
                "offset": offset,
            }
    finally:
        engine.dispose()


class SqlQueryRequest(BaseModel):
    query: str


@router.post("/{project_id}/database/query")
async def execute_database_query(
    project_id: uuid.UUID,
    payload: SqlQueryRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """Executes a SQL query against the active project database (read or write)."""
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project workspace not found")

    if project.blockhost_deployment_id:
        token = _extract_token(request, bearer_token)
        if not token:
            raise HTTPException(status_code=401, detail="Authentication token required")
        return await studio_sqlite_request(token=token, deployment_id=project.blockhost_deployment_id, operation="query", method="POST", json={"query": payload.query})

    sql = payload.query.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="SQL query cannot be empty")

    info = _get_project_db_info(project.workspace_path)
    from sqlalchemy import text
    engine = _create_project_db_engine(info)
    try:
        with engine.connect() as conn:
            res = conn.execute(text(sql))
            if res.returns_rows:
                keys = list(res.keys())
                rows = []
                for r in res.mappings():
                    row_dict = {}
                    for k, v in r.items():
                        if hasattr(v, "isoformat"):
                            row_dict[k] = v.isoformat()
                        else:
                            row_dict[k] = v
                    rows.append(row_dict)
                    if len(rows) >= 200:
                        break
                return {"type": "select", "columns": keys, "rows": rows, "count": len(rows)}
            else:
                conn.commit()
                return {"type": "mutation", "affected_rows": res.rowcount}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Query error: {str(e)}")
    finally:
        engine.dispose()


@router.post("/{project_id}/database/provision-blockhost-postgres")
async def provision_blockhost_postgres(
    project_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    bearer_token: Optional[str] = Depends(oauth2_scheme),
):
    """1-Click provisioning of a Blockhost Managed PostgreSQL 16 database for this project."""
    token = _extract_token(request, bearer_token)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication token required")
    import logging
    logger = logging.getLogger(__name__)
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(query)).scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project workspace not found")

    db_name = f"trivia_{str(project.id).replace('-', '')[:8]}"
    db_user = f"usr_{str(current_user.id).replace('-', '')[:10]}"
    db_pass = uuid.uuid4().hex[:16]

    connection_url = None
    database_id = None
    provider = "local-fallback"
    db_name_out = db_name
    db_user_out = db_user

    if settings.blockhost_auth_base:
        bh_project = await ensure_blockhost_project(
            token=token,
            name=project.name or f"trivia-{str(project.id)[:8]}",
            existing_id=project.blockhost_project_id,
        )
        bh_project_id = str(bh_project["id"])
        project.blockhost_project_id = bh_project_id

        data = await provision_postgres(
            token=token,
            blockhost_project_id=bh_project_id,
            name=f"trivia-{(project.name or 'db')[:20]}",
        )
        connection_url = data.get("connection_url")
        database_id = str(data.get("id")) if data.get("id") else None
        if database_id:
            project.blockhost_database_id = database_id
        provider = "Blockhost Managed PostgreSQL 16"
        db_name_out = data.get("db_name") or db_name
        db_user_out = data.get("db_username") or db_user

        # If an app already exists for this Studio project, inject DATABASE_URL on Blockhost.
        if database_id and project.blockhost_deployment_id:
            try:
                await connect_database_to_app(
                    token=token,
                    blockhost_project_id=bh_project_id,
                    database_id=database_id,
                    app_id=project.blockhost_deployment_id,
                )
            except HTTPException as exc:
                logger.warning("Could not connect Blockhost DB to app: %s", exc.detail)

        await db.commit()
    else:
        logger.warning("BLOCKHOST_API_URL unset — using local Postgres URI fallback")

    # Fallback to local containerized Postgres URI if standalone / Blockhost unavailable
    if not connection_url:
        connection_url = f"postgresql://{db_user}:{db_pass}@127.0.0.1:5432/{db_name}"
        provider = "local-fallback"

    # Write new connection string to .env in workspace
    env_file = Path(project.workspace_path) / ".env"
    content = ""
    if env_file.exists():
        content = env_file.read_text(encoding="utf-8", errors="replace")

    lines = [l for l in content.splitlines() if not l.startswith("DATABASE_URL=")]
    lines.append(f"DATABASE_URL={connection_url}")
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Restart sandbox so application binds to new PostgreSQL connection
    try:
        port, pid = sandbox_manager.restart_sandbox(str(project.id), project.sandbox_pid)
        project.sandbox_port = port
        project.sandbox_pid = pid
        await db.commit()
    except Exception as e:
        logger.warning(f"Could not restart sandbox after db switch: {e}")

    # Never echo the full password in the API response.
    redacted = connection_url
    if "@" in connection_url and "://" in connection_url:
        try:
            scheme, rest = connection_url.split("://", 1)
            creds, hostpart = rest.split("@", 1)
            if ":" in creds:
                user_part = creds.split(":", 1)[0]
                redacted = f"{scheme}://{user_part}:***@{hostpart}"
        except Exception:
            redacted = f"postgresql://{db_user_out}:***@host:5432/{db_name_out}"

    return {
        "status": "provisioned",
        "provider": provider,
        "connection_url": redacted,
        "database_id": database_id,
        "blockhost_project_id": project.blockhost_project_id,
        "database_name": db_name_out,
        "database_user": db_user_out,
        "engine": "postgresql",
        "version": "16",
        "owner_id": str(current_user.id),
    }




