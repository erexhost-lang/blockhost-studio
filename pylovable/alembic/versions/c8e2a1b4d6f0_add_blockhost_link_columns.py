"""Add Blockhost PaaS link columns to projects.

Revision ID: c8e2a1b4d6f0
Revises: bdf5994470fe
Create Date: 2026-09-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8e2a1b4d6f0"
down_revision: Union[str, None] = "bdf5994470fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("blockhost_project_id", sa.String(length=36), nullable=True))
    op.add_column("projects", sa.Column("blockhost_deployment_id", sa.String(length=36), nullable=True))
    op.add_column("projects", sa.Column("blockhost_database_id", sa.String(length=36), nullable=True))


def downgrade() -> None:
    op.drop_column("projects", "blockhost_database_id")
    op.drop_column("projects", "blockhost_deployment_id")
    op.drop_column("projects", "blockhost_project_id")
