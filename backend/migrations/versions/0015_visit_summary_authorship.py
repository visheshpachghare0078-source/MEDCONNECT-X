"""Track the clinician who authored a shared visit summary."""

from alembic import op
import sqlalchemy as sa

revision = "0015_visit_summary_authorship"
down_revision = "0014_availability_feedback"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("medical_records", sa.Column("created_by_user_id", sa.String(64), nullable=True))
    with op.batch_alter_table("medical_records") as batch_op:
        batch_op.create_foreign_key(
            "fk_medical_records_created_by_user_id_users",
            "users",
            ["created_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("medical_records") as batch_op:
        batch_op.drop_constraint("fk_medical_records_created_by_user_id_users", type_="foreignkey")
        batch_op.drop_column("created_by_user_id")
