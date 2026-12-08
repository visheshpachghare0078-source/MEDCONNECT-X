"""Store private doctor license verification document keys."""

from alembic import op
import sqlalchemy as sa


revision = "0024_doctor_verification_document"
down_revision = "0023_coordination_model_feedback"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "doctor_verifications",
        sa.Column("document_storage_key", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("doctor_verifications", "document_storage_key")
