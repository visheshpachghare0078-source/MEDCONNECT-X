"""Add structured privacy requests.

Revision ID: 0010_privacy_requests
Revises: 0009_profile_public_bio
Create Date: 2026-10-21
"""

from alembic import op
import sqlalchemy as sa


revision = "0010_privacy_requests"
down_revision = "0009_profile_public_bio"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("request_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="received"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_user_id", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_privacy_requests_status_created", "privacy_requests", ["status", "created_at"])
    op.create_index("ix_privacy_requests_user_created", "privacy_requests", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_privacy_requests_user_created", table_name="privacy_requests")
    op.drop_index("ix_privacy_requests_status_created", table_name="privacy_requests")
    op.drop_table("privacy_requests")

