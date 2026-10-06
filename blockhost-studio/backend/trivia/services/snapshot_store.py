"""Content-addressed version snapshots for project workspaces.

Each version checkpoint is a deterministic tar.gz blob stored under
SNAPSHOTS_DIR/<project_id>/<sha256(tar)>.tar.gz. The versions table keeps only
the blob hash plus cheap metadata, so re-snapshotting an unchanged tree adds no
row and no bytes: identical content maps to the same blob (within a project).
Legacy rows that still carry an inline JSON `snapshot` are read through
:meth:`SnapshotStore.restore_from_dict`.

The blob layout behind :class:`BlobBackend` is swappable — a future S3/R2
backend implements put/get/delete and callers stay untouched.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import logging
import os
import tarfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Protocol, Set

from backend.trivia.config import settings
from backend.trivia.services.workspace_files import is_ignored_dir, is_ignored_file

logger = logging.getLogger(__name__)

# Files above this size are left out of snapshots (with a warning), matching
# the per-file limit of the GitHub push path in api/projects.py.
MAX_FILE_BYTES = 5 * 1024 * 1024
# Hard ceiling on the total uncompressed size of a single snapshot; exceeding
# it aborts the snapshot instead of silently dropping content.
MAX_TOTAL_BYTES = 100 * 1024 * 1024


class SnapshotCapError(ValueError):
    """The workspace exceeds the total snapshot size cap."""


@dataclass
class SnapshotResult:
    blob_hash: str
    fingerprint: str
    file_count: int
    total_bytes: int
    payload_bytes: int
    skipped: list[str] = field(default_factory=list)


def build_snapshot_archive(files: Dict[str, bytes]) -> tuple[bytes, str, str, int]:
    """Serialize ``{rel_path: bytes}`` into a deterministic gzip-compressed tar.

    Returns ``(payload, blob_hash, fingerprint, total_bytes)``. Entries are
    sorted with fixed metadata (mtime 0, root ids, no gzip timestamp) so
    byte-identical trees produce byte-identical archives — the property the
    content-addressed dedup relies on. ``fingerprint`` is a sha256 over the
    sorted ``path:content_sha256`` lines, i.e. pure content identity with no
    mtime flakiness.
    """
    fingerprint_hasher = hashlib.sha256()
    for rel_path in sorted(files):
        content_hash = hashlib.sha256(files[rel_path]).hexdigest()
        fingerprint_hasher.update(f"{rel_path}:{content_hash}\n".encode("utf-8"))
    fingerprint = fingerprint_hasher.hexdigest()

    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for rel_path in sorted(files):
            data = files[rel_path]
            info = tarfile.TarInfo(name=rel_path)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as gz:
        gz.write(raw.getvalue())
    payload = compressed.getvalue()
    total = sum(len(data) for data in files.values())
    return payload, hashlib.sha256(payload).hexdigest(), fingerprint, total


class BlobBackend(Protocol):
    def put(self, project_id: str, blob_hash: str, payload: bytes) -> None: ...

    def get(self, project_id: str, blob_hash: str) -> Optional[bytes]: ...

    def delete(self, project_id: str, blob_hash: str) -> None: ...

    def list(self, older_than: Optional[float] = None) -> list[tuple[str, str]]: ...
    """All (project_id, blob_hash) pairs; with older_than, only blobs whose
    mtime is older than that epoch timestamp. Used by GC."""


class LocalDiskBlobBackend:
    """Content-addressed blobs at ``<root>/<project_id>/<sha256>.tar.gz``."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, project_id: str, blob_hash: str) -> Path:
        safe_project = "".join(c for c in str(project_id) if c.isalnum() or c == "-")
        return self.root / safe_project / f"{blob_hash}.tar.gz"

    def put(self, project_id: str, blob_hash: str, payload: bytes) -> None:
        path = self._path(project_id, blob_hash)
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(payload)
        tmp.replace(path)

    def get(self, project_id: str, blob_hash: str) -> Optional[bytes]:
        try:
            return self._path(project_id, blob_hash).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, project_id: str, blob_hash: str) -> None:
        path = self._path(project_id, blob_hash)
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()
        except OSError:
            pass

    def list(self, older_than: Optional[float] = None) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        if not self.root.exists():
            return out
        for project_dir in self.root.iterdir():
            if not project_dir.is_dir():
                continue
            for blob in project_dir.glob("*.tar.gz"):
                if older_than is not None and blob.stat().st_mtime >= older_than:
                    continue
                out.append((project_dir.name, blob.name[: -len(".tar.gz")]))
        return out


class SnapshotStore:
    def __init__(self, blobs: BlobBackend):
        self._blobs = blobs

    def create(self, project_id: str, workspace_path: str | Path) -> SnapshotResult:
        """Snapshot the workspace into a blob; identical trees dedupe.

        Raises :class:`SnapshotCapError` when the workspace exceeds
        MAX_TOTAL_BYTES. Files larger than MAX_FILE_BYTES are skipped with a
        warning (rollback to that version removes them, matching the GitHub
        push path's behavior).
        """
        base = Path(workspace_path).resolve()
        if not base.is_dir():
            raise FileNotFoundError(f"Workspace directory does not exist: {base}")

        files: Dict[str, bytes] = {}
        skipped: list[str] = []
        total = 0
        for root, dirs, filenames in os.walk(base):
            dirs[:] = [d for d in dirs if not is_ignored_dir(d)]
            for name in filenames:
                if is_ignored_file(name):
                    continue
                file_abs = Path(root) / name
                try:
                    size = file_abs.stat().st_size
                except OSError:
                    continue
                if size > MAX_FILE_BYTES:
                    skipped.append(file_abs.relative_to(base).as_posix())
                    continue
                total += size
                if total > MAX_TOTAL_BYTES:
                    raise SnapshotCapError(
                        f"Workspace exceeds the {MAX_TOTAL_BYTES // (1024 * 1024)} MB snapshot cap"
                    )
                try:
                    files[file_abs.relative_to(base).as_posix()] = file_abs.read_bytes()
                except OSError:
                    continue
        if skipped:
            logger.warning(
                "Snapshot for project %s skips %d oversized file(s): %s",
                project_id,
                len(skipped),
                ", ".join(skipped[:10]),
            )

        payload, blob_hash, fingerprint, total = build_snapshot_archive(files)
        self._blobs.put(str(project_id), blob_hash, payload)
        return SnapshotResult(
            blob_hash=blob_hash,
            fingerprint=fingerprint,
            file_count=len(files),
            total_bytes=total,
            payload_bytes=len(payload),
            skipped=skipped,
        )

    def list_files(self, project_id: str, blob_hash: str) -> Set[str]:
        """Relative paths of the files stored in a snapshot blob."""
        payload = self._blobs.get(str(project_id), blob_hash)
        if payload is None:
            raise FileNotFoundError(
                f"Snapshot blob {blob_hash} missing for project {project_id}"
            )
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as tar:
            return {m.name for m in tar.getmembers() if m.isfile()}

    def extract(self, project_id: str, blob_hash: str, dest: str | Path) -> None:
        payload = self._blobs.get(str(project_id), blob_hash)
        if payload is None:
            raise FileNotFoundError(
                f"Snapshot blob {blob_hash} missing for project {project_id}"
            )
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as tar:
            # "data" filter rejects traversal/absolute-path members on extract.
            tar.extractall(dest, filter="data")

    def restore(self, project_id: str, blob_hash: str, workspace_path: str | Path) -> None:
        """Restore a blob snapshot: extract, then delete files added since."""
        base = Path(workspace_path).resolve()
        keep = self.list_files(project_id, blob_hash)
        self.extract(project_id, blob_hash, base)
        _delete_stale_files(base, keep)

    async def prune_orphan_blobs(self, *, min_age_days: int = 7) -> dict:
        """GC: delete content-addressed blobs no Version row references anymore.

        Only blobs older than min_age_days are considered, so a blob created
        moments ago but not yet committed to the DB is never collected.
        """
        import time as _time

        from sqlalchemy import select

        from backend.trivia.db.models import Version
        from backend.trivia.db.session import AsyncSessionLocal

        cutoff = _time.time() - min_age_days * 86400
        candidates = self._blobs.list(older_than=cutoff)
        if not candidates:
            return {"scanned": 0, "deleted": 0}

        async with AsyncSessionLocal() as session:
            rows = await session.execute(select(Version.project_id, Version.blob_hash))
            referenced = {(str(pid), str(h)) for pid, h in rows.all()}

        deleted = 0
        for project_id, blob_hash in candidates:
            if (project_id, blob_hash) in referenced:
                continue
            self._blobs.delete(project_id, blob_hash)
            deleted += 1
        return {"scanned": len(candidates), "deleted": deleted}

    def restore_from_dict(self, workspace_path: str | Path, snapshot: Dict[str, str]) -> None:
        """Restore a legacy inline-JSON snapshot (rows predating blob storage)."""
        base = Path(workspace_path).resolve()
        for rel_path, content in snapshot.items():
            file_abs = (base / rel_path).resolve()
            if not file_abs.is_relative_to(base):
                continue
            file_abs.parent.mkdir(parents=True, exist_ok=True)
            file_abs.write_text(content, encoding="utf-8")
        _delete_stale_files(base, set(snapshot.keys()))


def _delete_stale_files(base: Path, keep: Set[str]) -> None:
    """Remove workspace files absent from the snapshot (rollback = exact restore).

    Ignored content (node_modules, sandbox.log, …) is never touched, and only
    now-empty directories are pruned.
    """
    for root, dirs, filenames in os.walk(base):
        dirs[:] = [d for d in dirs if not is_ignored_dir(d)]
        root_path = Path(root)
        for name in filenames:
            if is_ignored_file(name):
                continue
            rel = (root_path / name).relative_to(base).as_posix()
            if rel not in keep:
                try:
                    (root_path / name).unlink()
                except OSError:
                    logger.warning("Rollback could not delete stale file %s", root_path / name)
    for root, dirs, filenames in os.walk(base, topdown=False):
        root_path = Path(root)
        if root_path == base:
            continue
        try:
            root_path.rmdir()  # succeeds only when empty
        except OSError:
            pass




class S3BlobBackend:
    """S3-backed blob storage (multi-host Studio). Keys mirror the local
    layout: ``<project_id>/<sha256>.tar.gz`` — content-addressed and dedup'd."""

    def __init__(self, bucket: str, region: str, endpoint_url: str,
                 access_key: str, secret_key: str):
        import boto3

        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            region_name=region or None,
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key or None,
            aws_secret_access_key=secret_key or None,
        )

    def _key(self, project_id: str, blob_hash: str) -> str:
        safe_project = "".join(c for c in str(project_id) if c.isalnum() or c == "-")
        return f"{safe_project}/{blob_hash}.tar.gz"

    def put(self, project_id: str, blob_hash: str, payload: bytes) -> None:
        self._client.put_object(
            Bucket=self.bucket, Key=self._key(project_id, blob_hash),
            Body=payload, ContentType="application/gzip",
        )

    def get(self, project_id: str, blob_hash: str) -> Optional[bytes]:
        from botocore.exceptions import ClientError

        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=self._key(project_id, blob_hash))
            return resp["Body"].read()
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise

    def delete(self, project_id: str, blob_hash: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=self._key(project_id, blob_hash))

    def list(self, older_than: Optional[float] = None) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if not key.endswith(".tar.gz"):
                    continue
                if older_than is not None and obj["LastModified"].timestamp() >= older_than:
                    continue
                project_id, _, blob_hash = key[:-len(".tar.gz")].rpartition("/")
                if project_id and blob_hash:
                    out.append((project_id, blob_hash))
        return out


def _default_backend() -> "BlobBackend":
    if settings.S3_BUCKET:
        return S3BlobBackend(
            bucket=settings.S3_BUCKET,
            region=settings.S3_REGION,
            endpoint_url=settings.S3_ENDPOINT_URL,
            access_key=settings.S3_ACCESS_KEY_ID,
            secret_key=settings.S3_SECRET_ACCESS_KEY,
        )
    return LocalDiskBlobBackend(settings.SNAPSHOTS_DIR)


snapshot_store = SnapshotStore(_default_backend())
