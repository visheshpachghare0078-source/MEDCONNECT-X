"""Add category-only coordination request queue."""

from alembic import op
import sqlalchemy as sa


revision = "0022_coordination_requests"
down_revision = "0021_profile_photo_bucket"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "coordination_requests",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="received"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewer_user_id", sa.String(length=64), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_coordination_requests_status_created", "coordination_requests", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_coordination_requests_status_created", table_name="coordination_requests")
    op.drop_table("coordination_requests")
