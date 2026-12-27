"""Add optional user description message to privacy requests."""

from alembic import op
import sqlalchemy as sa


revision = "0025_privacy_request_description"
down_revision = "0024_doctor_verification_document"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "privacy_requests",
        sa.Column("description", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("privacy_requests", "description")
