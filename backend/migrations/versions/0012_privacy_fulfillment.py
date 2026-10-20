"""Add privacy fulfillment columns: account anonymisation, export tracking, and admin notes.

Revision ID: 0012_privacy_fulfillment
Revises: 0011_reviewer_foreign_key_indexes
Create Date: 2026-10-21
"""

from alembic import op
import sqlalchemy as sa


revision = "0012_privacy_fulfillment"
down_revision = "0011_reviewer_foreign_key_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users: track soft-deletion / anonymisation
    op.add_column("users", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("anonymized_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_deleted_at", "users", ["deleted_at"])

    # privacy_requests: track export generation and operator notes
    op.add_column(
        "privacy_requests",
        sa.Column("export_completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "privacy_requests",
        sa.Column("admin_notes", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("privacy_requests", "admin_notes")
    op.drop_column("privacy_requests", "export_completed_at")
    op.drop_index("ix_users_deleted_at", table_name="users")
    op.drop_column("users", "anonymized_at")
    op.drop_column("users", "deleted_at")
