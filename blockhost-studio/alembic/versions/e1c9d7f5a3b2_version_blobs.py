"""Version snapshots move to content-addressed blobs.

Adds blob_hash / fingerprint / file_count / payload_bytes to `versions` and
makes the inline `snapshot` JSON nullable (legacy rows keep it; new rows
reference blob storage — see backend/trivia/services/snapshot_store.py).

NOTE for existing SQLite databases: run scripts/migrate_snapshots_to_blobs.py
FIRST on large databases — it recreates the table (cheap when it drops the
inline payloads) and this migration then detects the new columns and no-ops.
Running this migration first also works, but batch-rebuilds the table with the
old payload data still inside it.

Revision ID: e1c9d7f5a3b2
Revises: d4e5a6b7c8d9
Create Date: 2026-10-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e1c9d7f5a3b2"
down_revision: Union[str, None] = "d4e5a6b7c8d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("versions")}
    if "blob_hash" in cols:
        # migrate_snapshots_to_blobs.py already rebuilt the table with the new
        # schema; nothing to do.
        return
    op.add_column("versions", sa.Column("blob_hash", sa.String(length=64), nullable=True))
    op.add_column("versions", sa.Column("fingerprint", sa.String(length=64), nullable=True))
    op.add_column("versions", sa.Column("file_count", sa.Integer(), nullable=True))
    op.add_column("versions", sa.Column("payload_bytes", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_versions_blob_hash"), "versions", ["blob_hash"], unique=False)
    with op.batch_alter_table("versions") as batch_op:
        batch_op.alter_column("snapshot", existing_type=sa.JSON(), nullable=True)


def downgrade() -> None:
    # Refuses (IntegrityError) if any row still has a NULL snapshot; migrate
    # those rows back inline or re-create them first.
    with op.batch_alter_table("versions") as batch_op:
        batch_op.alter_column("snapshot", existing_type=sa.JSON(), nullable=False)
    op.drop_index(op.f("ix_versions_blob_hash"), table_name="versions")
    op.drop_column("versions", "payload_bytes")
    op.drop_column("versions", "file_count")
    op.drop_column("versions", "fingerprint")
    op.drop_column("versions", "blob_hash")
