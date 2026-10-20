"""Add metadata and retention timestamps for private medical documents.

Revision ID: 0008_medical_record_documents
Revises: 0007_admin_totp_mfa
Create Date: 2026-10-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_medical_record_documents"
down_revision = "0007_admin_totp_mfa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "medical_record_documents",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("medical_record_id", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=128), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["medical_record_id"], ["medical_records.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(
        "ix_medical_record_documents_expiry",
        "medical_record_documents",
        ["expires_at"],
    )
    op.create_index(
        "ix_medical_record_documents_record",
        "medical_record_documents",
        ["medical_record_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_medical_record_documents_record", table_name="medical_record_documents")
    op.drop_index("ix_medical_record_documents_expiry", table_name="medical_record_documents")
    op.drop_table("medical_record_documents")
