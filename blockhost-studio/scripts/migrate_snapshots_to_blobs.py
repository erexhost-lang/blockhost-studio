#!/usr/bin/env python
"""One-off migration: move legacy inline version snapshots to blob storage.

The pre-blob versions table stored each checkpoint as a JSON blob in SQLite
(a 3.1 GB database for 34 versions). This script:

1. Refuses to run while the backend holds the database open.
2. Backs up the database (sqlite backup API, consistent snapshot).
3. Rebuilds the `versions` table with the new schema (blob_hash, fingerprint,
   file_count, payload_bytes; snapshot nullable), writing each legacy JSON
   payload as a deterministic tar.gz blob under SNAPSHOTS_DIR/<project_id>/.
4. VACUUMs to reclaim the space.

Dry-run by default (prints per-row sizes, changes nothing):

    venv/bin/python scripts/migrate_snapshots_to_blobs.py

Execute for real:

    venv/bin/python scripts/migrate_snapshots_to_blobs.py --yes

Run this BEFORE `alembic upgrade head` on large databases — the alembic
migration detects the rebuilt table and no-ops. Works from either repo root
or this directory.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

PYLOVABLE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYLOVABLE_ROOT))

from backend.trivia.config import settings  # noqa: E402
from backend.trivia.services.snapshot_store import (  # noqa: E402
    LocalDiskBlobBackend,
    build_snapshot_archive,
)

NEW_TABLE_DDL = """
CREATE TABLE versions_new (
    id CHAR(32) NOT NULL PRIMARY KEY,
    project_id CHAR(32) NOT NULL,
    snapshot TEXT,
    message VARCHAR NOT NULL,
    created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
    parent_id CHAR(32),
    blob_hash VARCHAR(64),
    fingerprint VARCHAR(64),
    file_count INTEGER,
    payload_bytes INTEGER
)
"""


def processes_holding_db(db_path: Path) -> list[int]:
    """PIDs of live processes with the database file open (/proc scan, linux)."""
    st = db_path.stat()
    db_key = (st.st_dev, st.st_ino)
    me = os.getpid()
    holders: list[int] = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name) == me:
            continue
        try:
            for fd in (proc / "fd").iterdir():
                try:
                    fd_st = fd.resolve().stat()
                except OSError:
                    continue
                if (fd_st.st_dev, fd_st.st_ino) == db_key:
                    holders.append(int(proc.name))
                    break
        except OSError:
            continue
    return holders


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def migrate(db_path: Path, blobs_root: Path, execute: bool) -> int:
    if not db_path.exists():
        print(f"error: database not found at {db_path}", file=sys.stderr)
        return 2

    holders = processes_holding_db(db_path)
    if holders:
        print(
            f"error: {db_path} is open by PID(s) {holders} — stop the Studio "
            "backend first, then re-run.",
            file=sys.stderr,
        )
        return 2

    con = sqlite3.connect(str(db_path), timeout=0.5)
    con.row_factory = sqlite3.Row
    tables = {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "versions" not in tables:
        print("error: no versions table found", file=sys.stderr)
        return 2

    rows = con.execute(
        "SELECT id, project_id, message, created_at, parent_id, snapshot "
        "FROM versions ORDER BY created_at"
    ).fetchall()
    legacy = [r for r in rows if r["snapshot"] is not None]
    db_bytes = db_path.stat().st_size
    print(f"database: {db_path} ({human(db_bytes)})")
    print(f"versions: {len(rows)} total, {len(legacy)} with inline JSON payloads")
    if not legacy:
        print("nothing to migrate.")
        return 0

    blobs = LocalDiskBlobBackend(blobs_root)

    if not execute:
        print("\nDRY RUN — per-row sizes (no changes made):\n")
        est_total = 0
        for row in legacy:
            files = {k: str(v).encode("utf-8") for k, v in json.loads(row["snapshot"]).items()}
            payload, _, _, total = build_snapshot_archive(files)
            est_total += len(payload)
            print(
                f"  {str(row['id'])[:8]}  files={len(files):4d}  "
                f"json={human(len(row['snapshot'])):>10}  ->  blob={human(len(payload)):>10}"
            )
        print(f"\nestimated blob storage: {human(est_total)}; expected DB after VACUUM: well under 1 MB")
        print("re-run with --yes to execute.")
        return 0

    # Consistent backup before touching anything.
    backup_path = db_path.with_name(f"{db_path.name}.backup-{time.strftime('%Y%m%d-%H%M%S')}")
    backup_con = sqlite3.connect(str(backup_path))
    print(f"\nbacking up database -> {backup_path} ...")
    con.backup(backup_con)
    backup_con.close()

    print("migrating rows...")
    con.execute("BEGIN IMMEDIATE")
    con.execute("DROP TABLE IF EXISTS versions_new")
    con.execute(NEW_TABLE_DDL)
    moved = 0
    started = time.time()
    for row in rows:
        if row["snapshot"] is None:
            con.execute(
                "INSERT INTO versions_new (id, project_id, message, created_at, parent_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (row["id"], row["project_id"], row["message"], row["created_at"], row["parent_id"]),
            )
            continue
        files = {k: str(v).encode("utf-8") for k, v in json.loads(row["snapshot"]).items()}
        payload, blob_hash, fingerprint, _total = build_snapshot_archive(files)
        blobs.put(row["project_id"], blob_hash, payload)
        con.execute(
            "INSERT INTO versions_new "
            "(id, project_id, blob_hash, fingerprint, file_count, payload_bytes, message, created_at, parent_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["id"],
                row["project_id"],
                blob_hash,
                fingerprint,
                len(files),
                len(payload),
                row["message"],
                row["created_at"],
                row["parent_id"],
            ),
        )
        moved += 1
        if moved % 5 == 0:
            print(f"  {moved}/{len(legacy)} rows... ({time.time() - started:.0f}s)")

    con.execute("DROP TABLE versions")
    con.execute("ALTER TABLE versions_new RENAME TO versions")
    con.execute("CREATE INDEX ix_versions_project_id ON versions (project_id)")
    con.execute("CREATE INDEX IF NOT EXISTS ix_versions_blob_hash ON versions (blob_hash)")
    con.commit()

    print("vacuuming (reclaims the freed pages)...")
    con.execute("VACUUM")
    con.close()

    after = db_path.stat().st_size
    print(f"\ndone: {moved} rows migrated, blobs in {blobs_root}")
    print(f"database size: {human(db_bytes)} -> {human(after)}")
    print(f"backup kept at: {backup_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=PYLOVABLE_ROOT / "trivia.db", help="path to trivia.db")
    parser.add_argument("--blobs-root", type=Path, default=None, help="snapshot blob root (default: settings.SNAPSHOTS_DIR)")
    parser.add_argument("--yes", action="store_true", help="execute for real (default: dry run)")
    args = parser.parse_args()

    blobs_root = args.blobs_root or settings.SNAPSHOTS_DIR
    return migrate(args.db, blobs_root, execute=args.yes)


if __name__ == "__main__":
    raise SystemExit(main())
