"""Add shared fixed-window rate-limit counters.

Revision ID: 0005_rate_limit_buckets
Revises: 0004_revoked_access_tokens
Create Date: 2026-10-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_rate_limit_buckets"
down_revision = "0004_revoked_access_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_buckets",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.String(length=80), nullable=False),
        sa.Column("window_start", sa.Integer(), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key_hash", "scope", "window_start"),
    )
    op.create_index(
        "ix_rate_limit_buckets_window_start",
        "rate_limit_buckets",
        ["window_start"],
    )


def downgrade() -> None:
    op.drop_index("ix_rate_limit_buckets_window_start", table_name="rate_limit_buckets")
    op.drop_table("rate_limit_buckets")
