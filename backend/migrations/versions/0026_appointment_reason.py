"""Add optional visit reason column to appointments."""

from alembic import op
import sqlalchemy as sa


revision = "0026_appointment_reason"
down_revision = "0025_privacy_request_description"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "appointments",
        sa.Column("reason", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("appointments", "reason")
