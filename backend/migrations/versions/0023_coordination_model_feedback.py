"""Store model suggestion and version beside the patient-confirmed category."""

from alembic import op
import sqlalchemy as sa


revision = "0023_coordination_model_feedback"
down_revision = "0022_coordination_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "coordination_requests",
        sa.Column("suggested_category", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "coordination_requests",
        sa.Column("model_version", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("coordination_requests", "model_version")
    op.drop_column("coordination_requests", "suggested_category")
