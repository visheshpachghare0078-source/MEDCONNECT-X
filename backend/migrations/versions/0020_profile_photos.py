"""Add private profile photo storage references.

Revision ID: 0020_profile_photos
Revises: 0019_clinical_intelligence
"""

from alembic import op
import sqlalchemy as sa


revision = "0020_profile_photos"
down_revision = "0019_clinical_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("photo_storage_key", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("profiles", "photo_storage_key")
