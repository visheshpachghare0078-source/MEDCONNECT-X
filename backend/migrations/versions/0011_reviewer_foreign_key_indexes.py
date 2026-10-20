"""Index reviewer and connection-closing foreign keys.

Revision ID: 0011_reviewer_foreign_key_indexes
Revises: 0010_privacy_requests
Create Date: 2026-10-21
"""

from alembic import op


revision = "0011_reviewer_foreign_key_indexes"
down_revision = "0010_privacy_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_care_connections_closed_by_user_id",
        "care_connections",
        ["closed_by_user_id"],
    )
    op.create_index(
        "ix_doctor_verifications_reviewed_by_user_id",
        "doctor_verifications",
        ["reviewed_by_user_id"],
    )
    op.create_index(
        "ix_privacy_requests_reviewer_user_id",
        "privacy_requests",
        ["reviewer_user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_privacy_requests_reviewer_user_id", table_name="privacy_requests"
    )
    op.drop_index(
        "ix_doctor_verifications_reviewed_by_user_id",
        table_name="doctor_verifications",
    )
    op.drop_index(
        "ix_care_connections_closed_by_user_id", table_name="care_connections"
    )
