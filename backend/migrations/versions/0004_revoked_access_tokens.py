"""Add server-side access-token revocation.

Revision ID: 0004_revoked_access_tokens
Revises: 0003_audit_events_append_only
Create Date: 2026-10-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_revoked_access_tokens"
down_revision = "0003_audit_events_append_only"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "revoked_access_tokens",
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("jti"),
    )
    op.create_index(
        "ix_revoked_access_tokens_expires_at",
        "revoked_access_tokens",
        ["expires_at"],
    )
    op.create_index(
        "ix_revoked_access_tokens_user_id",
        "revoked_access_tokens",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_revoked_access_tokens_user_id", table_name="revoked_access_tokens")
    op.drop_index("ix_revoked_access_tokens_expires_at", table_name="revoked_access_tokens")
    op.drop_table("revoked_access_tokens")
