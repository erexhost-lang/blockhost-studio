"""Add pending_credit_spends for offline-tolerant credit settlement.

Revision ID: d4e5a6b7c8d9
Revises: c8e2a1b4d6f0
Create Date: 2026-10-02
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e5a6b7c8d9"
down_revision: Union[str, None] = "c8e2a1b4d6f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pending_credit_spends",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False, unique=True),
        sa.Column("product", sa.String(length=40), nullable=False, server_default="trivia"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("pending_credit_spends")
