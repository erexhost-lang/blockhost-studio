import os
import re
import uuid
import mimetypes
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from backend.trivia.deps import get_db, get_current_user
from backend.trivia.db.models import Project, User

router = APIRouter(prefix="/projects", tags=["assets"])

ALLOWED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".ico", ".bmp", ".avif"
}

MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

# SVGs are XML documents the browser executes as HTML when navigated to
# directly, so an uploaded SVG can carry stored XSS (scripts, event handlers,
# javascript: URLs, embedded objects). Uploaded SVGs are validated and any
# dangerous construct is rejected outright (audit H-5).
_SVG_BLOCKED_TAGS = {
    "script", "foreignobject", "iframe", "embed", "object", "handler", "audio", "video",
}
_SVG_BLOCKED_ATTR_VALUES = ("javascript:", "data:text/html", "vbscript:")


def _validate_svg(data: bytes) -> None:
    import xml.etree.ElementTree as ET

    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid SVG file: {exc}",
        )

    def _tag_name(tag: str) -> str:
        return tag.rsplit("}", 1)[-1].lower()

    def _check(elem) -> None:
        if _tag_name(elem.tag) in _SVG_BLOCKED_TAGS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"SVG rejected: <{_tag_name(elem.tag)}> elements are not allowed",
            )
        for attr_name, attr_value in elem.attrib.items():
            name = attr_name.rsplit("}", 1)[-1].lower()
            if name.startswith("on"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"SVG rejected: event handler attribute '{attr_name}' is not allowed",
                )
            lowered = (attr_value or "").strip().lower().replace(" ", "").replace("\t", "")
            if any(sig in lowered for sig in _SVG_BLOCKED_ATTR_VALUES):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"SVG rejected: URL scheme in '{attr_name}' is not allowed",
                )
        for child in elem:
            _check(child)

    _check(root)

class AssetResponse(BaseModel):
    filename: str
    original_name: str
    web_path: str
    size_bytes: int
    mime_type: str

class AssetListResponse(BaseModel):
    assets: List[AssetResponse]

def _sanitize_filename(name: str) -> tuple[str, str]:
    """Returns (sanitized_stem, clean_extension). Raises HTTPException if extension invalid."""
    if not name:
        name = "upload.png"
    
    p = Path(name)
    ext = p.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )
    
    stem = p.stem.lower()
    clean_stem = re.sub(r"[^a-z0-9_-]+", "-", stem).strip("-")
    if not clean_stem:
        clean_stem = "asset"
    # Cap length of stem
    clean_stem = clean_stem[:40]
    return clean_stem, ext

def _get_uploads_dir(workspace_path: str) -> Path:
    base = Path(workspace_path).resolve()
    uploads_dir = (base / "public" / "uploads").resolve()
    if not uploads_dir.is_relative_to(base):
        raise HTTPException(status_code=403, detail="Access denied: invalid uploads path")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    return uploads_dir

async def _get_owned_project(project_id: uuid.UUID, db: AsyncSession, current_user: User) -> Project:
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found or workspace missing")
    return project

@router.post("/{project_id}/assets", response_model=AssetResponse)
async def upload_asset(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Uploads an image asset to the project's `public/uploads/` directory for use in web pages."""
    project = await _get_owned_project(project_id, db, current_user)
    uploads_dir = _get_uploads_dir(project.workspace_path)

    clean_stem, ext = _sanitize_filename(file.filename or "image.png")
    unique_suffix = uuid.uuid4().hex[:6]
    final_filename = f"{clean_stem}_{unique_suffix}{ext}"
    target_path = uploads_dir / final_filename

    # Read and stream with size check
    total_bytes = 0
    chunk_size = 64 * 1024
    with target_path.open("wb") as out_f:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > MAX_FILE_SIZE:
                # Cleanup partially written file
                out_f.close()
                target_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File exceeds maximum upload limit of {MAX_FILE_SIZE // (1024 * 1024)} MB"
                )
            out_f.write(chunk)

    if ext == ".svg":
        try:
            _validate_svg(target_path.read_bytes())
        except HTTPException:
            target_path.unlink(missing_ok=True)
            raise

    guessed_mime, _ = mimetypes.guess_type(final_filename)
    mime_type = file.content_type or guessed_mime or "application/octet-stream"

    return AssetResponse(
        filename=final_filename,
        original_name=file.filename or final_filename,
        web_path=f"/uploads/{final_filename}",
        size_bytes=total_bytes,
        mime_type=mime_type,
    )

@router.get("/{project_id}/assets", response_model=AssetListResponse)
async def list_assets(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists all assets uploaded to the project's `public/uploads/` directory."""
    project = await _get_owned_project(project_id, db, current_user)
    uploads_dir = Path(project.workspace_path).resolve() / "public" / "uploads"

    if not uploads_dir.exists() or not uploads_dir.is_dir():
        return AssetListResponse(assets=[])

    assets: List[AssetResponse] = []
    for f in sorted(uploads_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if f.is_file() and not f.name.startswith("."):
            ext = f.suffix.lower()
            if ext in ALLOWED_EXTENSIONS:
                mime_type, _ = mimetypes.guess_type(f.name)
                assets.append(
                    AssetResponse(
                        filename=f.name,
                        original_name=f.name,
                        web_path=f"/uploads/{f.name}",
                        size_bytes=f.stat().st_size,
                        mime_type=mime_type or "image/png",
                    )
                )

    return AssetListResponse(assets=assets)

@router.delete("/{project_id}/assets/{filename}")
async def delete_asset(
    project_id: uuid.UUID,
    filename: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deletes an asset from the project's `public/uploads/` directory."""
    project = await _get_owned_project(project_id, db, current_user)
    uploads_dir = _get_uploads_dir(project.workspace_path)

    # Validate filename is a simple basename, preventing path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    target = (uploads_dir / filename).resolve()
    if not target.is_relative_to(uploads_dir) or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Asset not found")

    target.unlink()
    return {"status": "deleted", "filename": filename}
