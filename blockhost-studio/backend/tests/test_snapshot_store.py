"""Tests for the content-addressed snapshot store (services/snapshot_store.py)."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.trivia.services import snapshot_store as store_mod
from backend.trivia.services.snapshot_store import (
    LocalDiskBlobBackend,
    SnapshotCapError,
    SnapshotStore,
    build_snapshot_archive,
)


@pytest.fixture()
def env(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    blobs_root = tmp_path / "snapshots"
    store = SnapshotStore(LocalDiskBlobBackend(blobs_root))
    return ws, blobs_root, store


def _write(ws: Path, rel: str, content: bytes | str):
    p = ws / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content.encode() if isinstance(content, str) else content)


def test_roundtrip_binary_and_ignores(env):
    ws, blobs_root, store = env
    _write(ws, "app/page.tsx", "export default 1;\n")
    _write(ws, "public/logo.png", bytes(range(256)) * 8)  # binary
    _write(ws, "node_modules/react/index.js", "junk")
    _write(ws, ".git/config", "junk")
    _write(ws, ".venv/pyvenv.cfg", "junk")
    _write(ws, "dist/bundle.js", "junk")
    _write(ws, "sandbox.log", "junk")
    _write(ws, "package-lock.json", "junk")
    _write(ws, "__pycache__/x.pyc", "junk")

    result = store.create("p1", ws)
    assert result.file_count == 2
    assert result.blob_hash and result.fingerprint
    assert result.payload_bytes < result.total_bytes  # compressed

    out = store.extract("p1", result.blob_hash, ws.parent / "restored")
    assert (ws.parent / "restored" / "app/page.tsx").read_text() == "export default 1;\n"
    assert (ws.parent / "restored" / "public/logo.png").read_bytes() == bytes(range(256)) * 8
    assert not (ws.parent / "restored" / "node_modules").exists()


def test_restore_deletes_extras_but_keeps_ignored(env):
    ws, _blobs_root, store = env
    _write(ws, "a.txt", "v1")
    result = store.create("p2", ws)

    _write(ws, "a.txt", "v2")
    _write(ws, "added-later.txt", "new")
    _write(ws, "node_modules/pkg/index.js", "dep")
    _write(ws, "deep/added/nested.txt", "new")

    store.restore("p2", result.blob_hash, ws)
    assert (ws / "a.txt").read_text() == "v1"
    assert not (ws / "added-later.txt").exists()
    assert not (ws / "deep").exists()  # pruned once empty
    assert (ws / "node_modules/pkg/index.js").exists()  # never touched


def test_fingerprint_and_dedup(env):
    ws, blobs_root, store = env
    _write(ws, "a.txt", "hello")
    first = store.create("p3", ws)

    # Same content again (mtime changed below via re-write of identical bytes)
    _write(ws, "a.txt", "hello")
    second = store.create("p3", ws)
    assert first.fingerprint == second.fingerprint
    assert first.blob_hash == second.blob_hash
    # Content-addressed: no second blob file on disk
    blobs = list((blobs_root / "p3").glob("*.tar.gz"))
    assert len(blobs) == 1

    _write(ws, "a.txt", "changed")
    third = store.create("p3", ws)
    assert third.fingerprint != first.fingerprint
    assert third.blob_hash != first.blob_hash


def test_deterministic_archive():
    files = {"b.txt": b"two", "a.txt": b"one"}
    p1, h1, f1, _ = build_snapshot_archive(files)
    p2, h2, f2, _ = build_snapshot_archive(dict(reversed(list(files.items()))))
    assert p1 == p2 and h1 == h2 and f1 == f2


def test_per_file_cap_skips(env, monkeypatch):
    ws, _blobs_root, store = env
    monkeypatch.setattr(store_mod, "MAX_FILE_BYTES", 100)
    _write(ws, "small.txt", "ok")
    _write(ws, "big.bin", "x" * 250)

    result = store.create("p4", ws)
    assert result.file_count == 1
    assert result.skipped == ["big.bin"]

    # Big file never made it into the blob
    names = store.list_files("p4", result.blob_hash)
    assert names == {"small.txt"}


def test_total_cap_raises(env, monkeypatch):
    ws, _blobs_root, store = env
    monkeypatch.setattr(store_mod, "MAX_TOTAL_BYTES", 50)
    _write(ws, "a.txt", "x" * 40)
    _write(ws, "b.txt", "y" * 40)

    with pytest.raises(SnapshotCapError):
        store.create("p5", ws)


def test_restore_from_dict_legacy(env):
    ws, _blobs_root, store = env
    _write(ws, "old.txt", "legacy")
    _write(ws, "extra.txt", "added later")
    store.restore_from_dict(ws, {"old.txt": "legacy", "nested/new.txt": "from json"})
    assert (ws / "old.txt").read_text() == "legacy"
    assert (ws / "nested/new.txt").read_text() == "from json"
    assert not (ws / "extra.txt").exists()


def test_restore_from_dict_refuses_escape(env, tmp_path):
    ws, _blobs_root, store = env
    outside = tmp_path / "outside.txt"
    outside.write_text("victim")
    store.restore_from_dict(ws, {"../outside.txt": "pwned"})
    assert outside.read_text() == "victim"


# ---------------------------------------------------------------------------
# Migration script (run as a subprocess against a seeded legacy DB)
# ---------------------------------------------------------------------------

_SCRIPT = _ROOT / "scripts" / "migrate_snapshots_to_blobs.py"

_LEGACY_DDL = """
CREATE TABLE versions (
    id CHAR(32) NOT NULL PRIMARY KEY,
    project_id CHAR(32) NOT NULL,
    snapshot TEXT NOT NULL,
    message VARCHAR NOT NULL,
    created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
    parent_id CHAR(32)
);
CREATE INDEX ix_versions_project_id ON versions (project_id);
"""


def _seed_legacy_db(db_path: Path) -> dict[str, str]:
    con = sqlite3.connect(db_path)
    con.executescript(_LEGACY_DDL)
    snapshots = {}
    for i, (pid, files) in enumerate(
        [
            ("11111111-1111-1111-1111-111111111111", {"a.txt": "alpha " * 40000, "n/b.bin": "binaryish"}),
            ("22222222-2222-2222-2222-222222222222", {"c.txt": "gamma " * 50000}),
        ]
    ):
        snapshot = json.dumps(files)
        snapshots[pid] = snapshot
        con.execute(
            "INSERT INTO versions (id, project_id, snapshot, message) VALUES (?, ?, ?, ?)",
            (f"row-{i:028d}", pid, snapshot, f"checkpoint {i}"),
        )
    con.commit()
    con.close()
    return snapshots


def test_migration_script_executes_and_vacuum(tmp_path):
    db = tmp_path / "trivia.db"
    blobs_root = tmp_path / "blobs"
    _seed_legacy_db(db)
    size_before = db.stat().st_size

    proc = subprocess.run(
        [sys.executable, str(_SCRIPT), "--db", str(db), "--blobs-root", str(blobs_root), "--yes"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr

    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    cols = {r["name"] for r in con.execute("PRAGMA table_info(versions)")}
    assert {"blob_hash", "fingerprint", "file_count", "payload_bytes"} <= cols
    for row in con.execute("SELECT * FROM versions ORDER BY message"):
        assert row["snapshot"] is None
        assert row["blob_hash"] and row["fingerprint"]
        assert row["payload_bytes"] and row["payload_bytes"] > 0
        blob = blobs_root / row["project_id"] / f"{row['blob_hash']}.tar.gz"
        assert blob.exists()
    assert con.execute("SELECT count(*) FROM versions").fetchone()[0] == 2
    con.close()

    assert list(tmp_path.glob("trivia.db.backup-*"))
    assert db.stat().st_size < size_before  # VACUUM reclaimed the JSON


def test_migration_script_dry_run_changes_nothing(tmp_path):
    db = tmp_path / "trivia.db"
    blobs_root = tmp_path / "blobs"
    _seed_legacy_db(db)

    proc = subprocess.run(
        [sys.executable, str(_SCRIPT), "--db", str(db), "--blobs-root", str(blobs_root)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "DRY RUN" in proc.stdout
    assert not blobs_root.exists()
    assert not list(tmp_path.glob("trivia.db.backup-*"))

    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM versions WHERE snapshot IS NOT NULL").fetchone()[0] == 2
    con.close()


def test_migration_script_is_idempotent(tmp_path):
    db = tmp_path / "trivia.db"
    blobs_root = tmp_path / "blobs"
    _seed_legacy_db(db)
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, str(_SCRIPT), "--db", str(db), "--blobs-root", str(blobs_root), "--yes"],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr
    assert "nothing to migrate" in proc.stdout
