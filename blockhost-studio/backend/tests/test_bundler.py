"""Tests for the workspace bundler used by the Blockhost deploy pipeline.

The bundler module is stdlib-only, so it is loaded directly from its file path
instead of importing the trivia package (which pulls FastAPI/config with it).
"""
import importlib.util
import io
import tarfile
from pathlib import Path

import pytest

_BUNDLER_PATH = Path(__file__).resolve().parents[1] / "trivia" / "services" / "bundler.py"
_spec = importlib.util.spec_from_file_location("trivia_bundler", _BUNDLER_PATH)
bundler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundler)


def _member_names(archive: bytes) -> set[str]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return set(tar.getnames())


def _write_workspace(root: Path) -> None:
    (root / "main.py").write_text("app = 1\n", encoding="utf-8")
    (root / "app").mkdir()
    (root / "app" / "page.py").write_text("page = 1\n", encoding="utf-8")
    dist = root / ".xania" / "web" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<html></html>", encoding="utf-8")
    (root / ".venv" / "lib").mkdir(parents=True)
    (root / ".venv" / "lib" / "site.py").write_text("x", encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "main.cpython-312.pyc").write_bytes(b"x")
    (root / "node_modules" / "react").mkdir(parents=True)
    (root / "node_modules" / "react" / "index.js").write_text("x", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("x", encoding="utf-8")
    (root / ".env").write_text("SECRET=1", encoding="utf-8")
    (root / "sandbox.log").write_text("log", encoding="utf-8")
    (root / "db.sqlite3").write_bytes(b"x")


def test_bundle_includes_compiled_xania_dist(tmp_path):
    """The compiled SPA must ship: Blockhost's Xania Dockerfile runs no npm build."""
    _write_workspace(tmp_path)
    archive, file_count, _ = bundler.create_workspace_bundle(tmp_path)
    names = _member_names(archive)
    assert ".xania/web/dist/index.html" in names
    assert "main.py" in names
    assert "app/page.py" in names
    assert file_count == len(names)


def test_bundle_excludes_venv_caches_git_secrets(tmp_path):
    _write_workspace(tmp_path)
    names = _member_names(bundler.create_workspace_bundle(tmp_path)[0])
    for excluded in (
        ".venv/lib/site.py",
        "__pycache__/main.cpython-312.pyc",
        "node_modules/react/index.js",
        ".git/config",
        ".env",
        "sandbox.log",
        "db.sqlite3",
    ):
        assert excluded not in names


def test_bundle_excludes_root_dist_but_keeps_nested(tmp_path):
    _write_workspace(tmp_path)
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "bundle.js").write_text("x", encoding="utf-8")
    names = _member_names(bundler.create_workspace_bundle(tmp_path)[0])
    assert "dist/bundle.js" not in names
    assert ".xania/web/dist/index.html" in names


def test_bundle_honors_gitignore(tmp_path):
    _write_workspace(tmp_path)
    (tmp_path / "secret.txt").write_text("x", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("secret.txt\n", encoding="utf-8")
    names = _member_names(bundler.create_workspace_bundle(tmp_path)[0])
    assert "secret.txt" not in names


def test_bundle_rejects_oversize(tmp_path):
    (tmp_path / "main.py").write_text("app = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="exceeds maximum limit"):
        bundler.create_workspace_bundle(tmp_path, max_size_mb=0)


def test_bundle_rejects_empty_workspace(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        bundler.create_workspace_bundle(tmp_path)


def test_bundle_rejects_missing_dir(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        bundler.create_workspace_bundle(tmp_path / "nope")


def test_compute_workspace_tree_hash(tmp_path):
    from backend.trivia.api.projects import compute_workspace_tree_hash

    (tmp_path / "main.py").write_text("app = 1\n", encoding="utf-8")
    (tmp_path / "utils.py").write_text("def helper(): pass\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("git config", encoding="utf-8")

    h1 = compute_workspace_tree_hash(tmp_path)
    assert len(h1) == 64
    assert h1 == compute_workspace_tree_hash(tmp_path)

    # Git directory modification must not change project tree hash
    (tmp_path / ".git" / "config").write_text("git config changed", encoding="utf-8")
    assert h1 == compute_workspace_tree_hash(tmp_path)

    # Actual file modification must update tree hash
    (tmp_path / "main.py").write_text("app = 2\n", encoding="utf-8")
    assert h1 != compute_workspace_tree_hash(tmp_path)

