"""Add explicit publication preference for doctor profile biographies.

Revision ID: 0009_profile_public_bio
Revises: 0008_medical_record_documents
Create Date: 2026-10-21
"""

from alembic import op
import sqlalchemy as sa


revision = "0009_profile_public_bio"
down_revision = "0008_medical_record_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column("bio_public", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("profiles", "bio_public")
