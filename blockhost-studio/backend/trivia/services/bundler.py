"""Workspace bundling for Blockhost deploys.

Ported from Tiaga's ``tiaga/cloud/bundler.py`` so the studio and the CLI
produce identical source bundles. One deliberate difference: patterns that
match *any* path component (``dist``, ``build``, ``out``) would strip
``.xania/web/dist`` — the compiled SPA that Blockhost's Xania runtime serves,
since its Dockerfile runs no npm build. Those three are therefore excluded
only at the workspace root here.
"""
from __future__ import annotations

import fnmatch
import io
import os
import tarfile
from pathlib import Path

DEFAULT_WORKSPACE_EXCLUDE_PATTERNS = [
    # VCS
    ".git",
    ".git/**",
    ".gitignore",
    ".hg",
    ".svn",
    # Virtualenvs & Package Managers
    ".venv",
    ".venv/**",
    "venv",
    "venv/**",
    "env",
    "env/**",
    "node_modules",
    "node_modules/**",
    # Python Caches & Compiled files
    "__pycache__",
    "__pycache__/**",
    "*.pyc",
    "*.pyo",
    "*.pyd",
    ".pytest_cache",
    ".pytest_cache/**",
    ".mypy_cache",
    ".mypy_cache/**",
    ".ruff_cache",
    ".ruff_cache/**",
    # Databases & Heavy State
    "*.sqlite",
    "*.sqlite3",
    "*.db",
    "*.db-journal",
    "*.db-wal",
    "*.db-shm",
    # Secrets & Env Files (never leaked to the cloud bundle)
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.crt",
    # CLI / studio meta
    ".blockhost",
    ".blockhost/**",
    ".tiaga",
    ".tiaga/**",
    # IDE & System
    ".idea",
    ".idea/**",
    ".vscode",
    ".vscode/**",
    ".DS_Store",
    "Thumbs.db",
    # Studio runtime artifacts
    "sandbox.log",
    "sandbox.log.*",
    # Build artifacts matched anywhere EXCEPT .xania/web (see module docstring)
    "*.egg-info",
    "*.egg-info/**",
    ".next",
    ".next/**",
]

# Excluded only at the workspace root — nested build outputs like
# .xania/web/dist must ship to Blockhost.
ROOT_ONLY_BUILD_DIRS = ("dist", "build", "out")

MAX_BUNDLE_SIZE_MB = 100


def _load_ignore_file(file_path: Path) -> list[str]:
    patterns: list[str] = []
    if file_path.exists():
        try:
            for line in file_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    patterns.append(line)
        except Exception:
            pass
    return patterns


def _is_ignored(rel_path: str, patterns: list[str]) -> bool:
    rel_path = rel_path.replace("\\", "/")
    parts = rel_path.split("/")

    # Root-level build artifact dirs (dist/, build/, out/) stay excluded…
    if parts and parts[0] in ROOT_ONLY_BUILD_DIRS:
        return True

    for pattern in patterns:
        pattern = pattern.replace("\\", "/").rstrip("/")

        # Direct name match anywhere in hierarchy
        if any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True

        # Relative path match
        if fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(rel_path, f"{pattern}/*"):
            return True

    return False


def create_workspace_bundle(
    source_dir: Path,
    max_size_mb: int = MAX_BUNDLE_SIZE_MB,
) -> tuple[bytes, int, int]:
    """Create an in-memory .tar.gz of *source_dir*.

    Returns ``(archive_bytes, file_count, compressed_size)``. Raises
    ``ValueError`` if the compressed bundle exceeds ``max_size_mb`` or the
    directory is missing/empty.
    """
    source_dir = source_dir.resolve()
    if not source_dir.exists() or not source_dir.is_dir():
        raise ValueError(f"Source directory does not exist: {source_dir}")

    patterns = list(DEFAULT_WORKSPACE_EXCLUDE_PATTERNS)
    patterns.extend(_load_ignore_file(source_dir / ".gitignore"))
    patterns.extend(_load_ignore_file(source_dir / ".blockignore"))

    buffer = io.BytesIO()
    file_count = 0

    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for root, dirs, files in os.walk(source_dir):
            rel_root = os.path.relpath(root, source_dir)
            if rel_root == ".":
                rel_root = ""

            # Prune ignored directories in-place so we never descend into them
            dirs_to_keep = []
            for d in dirs:
                dir_rel = os.path.normpath(os.path.join(rel_root, d)).replace("\\", "/")
                if not _is_ignored(dir_rel, patterns):
                    dirs_to_keep.append(d)
            dirs[:] = dirs_to_keep

            for f in files:
                file_rel = os.path.normpath(os.path.join(rel_root, f)).replace("\\", "/")
                if _is_ignored(file_rel, patterns):
                    continue

                full_path = Path(root) / f
                if full_path.is_symlink():
                    # Only keep symlinks that resolve inside the workspace. An
                    # external target becomes an arbitrary file read/write
                    # primitive when the archive is extracted elsewhere.
                    try:
                        if not full_path.resolve().is_relative_to(source_dir):
                            continue
                    except OSError:
                        continue

                try:
                    tar.add(str(full_path), arcname=file_rel, recursive=False)
                    file_count += 1
                except Exception:
                    pass

    archive_bytes = buffer.getvalue()
    compressed_size = len(archive_bytes)

    if file_count == 0:
        raise ValueError(f"Workspace is empty (nothing to bundle): {source_dir}")

    max_bytes = max_size_mb * 1024 * 1024
    if compressed_size > max_bytes:
        raise ValueError(
            f"Bundle size ({compressed_size / 1024 / 1024:.1f} MB) exceeds maximum limit of "
            f"{max_size_mb} MB. Add large files or media to .blockignore."
        )

    return archive_bytes, file_count, compressed_size
