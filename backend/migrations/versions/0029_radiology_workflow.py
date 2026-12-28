"""Add radiology technician profiles, connections, X-ray submissions, and reports."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0029_radiology_workflow"
down_revision = "0028_ct_screening"
branch_labels = None
depends_on = None


def _ensure_index(inspector: sa.Inspector, table: str, name: str, cols: list[str]) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table)}
    if name not in existing:
        op.create_index(name, table, cols)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    user_cols = {col["name"] for col in inspector.get_columns("users")}
    if "is_active" not in user_cols:
        op.add_column(
            "users",
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        )

    if "technician_profiles" not in existing_tables:
        op.create_table(
            "technician_profiles",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "user_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
                unique=True,
            ),
            sa.Column("mobile_number", sa.String(length=32), nullable=False),
            sa.Column("qualification", sa.String(length=255), nullable=False),
            sa.Column("diagnostic_centre", sa.String(length=255), nullable=False),
            sa.Column("certification_document_key", sa.String(length=255), nullable=True),
            sa.Column("verification_status", sa.String(length=32), nullable=False),
            sa.Column("reviewer_note", sa.Text(), nullable=True),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    _ensure_index(
        sa.inspect(bind),
        "technician_profiles",
        "ix_technician_profiles_verification_status",
        ["verification_status"],
    )

    if "doctor_technician_connections" not in existing_tables:
        op.create_table(
            "doctor_technician_connections",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "doctor_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "technician_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("initiated_by", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        )
    insp2 = sa.inspect(bind)
    _ensure_index(insp2, "doctor_technician_connections", "ix_doc_tech_doctor_status", ["doctor_id", "status"])
    _ensure_index(insp2, "doctor_technician_connections", "ix_doc_tech_tech_status", ["technician_id", "status"])

    if "radiology_case_authorizations" not in existing_tables:
        op.create_table(
            "radiology_case_authorizations",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "doctor_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "technician_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "patient_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("scan_type", sa.String(length=64), nullable=False),
            sa.Column("active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    _ensure_index(
        sa.inspect(bind),
        "radiology_case_authorizations",
        "ix_rad_auth_tech_patient",
        ["technician_id", "patient_id"],
    )

    if "radiology_submissions" not in existing_tables:
        op.create_table(
            "radiology_submissions",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "patient_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "assigned_radiologist_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "uploaded_by_user_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("upload_source", sa.String(length=32), nullable=False),
            sa.Column("scan_type", sa.String(length=64), nullable=False),
            sa.Column("scan_date", sa.Date(), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("storage_key", sa.String(length=255), nullable=False),
            sa.Column("content_type", sa.String(length=100), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False),
            sa.Column("image_sha256", sa.String(length=64), nullable=False),
            sa.Column("verification_status", sa.String(length=32), nullable=False),
            sa.Column("ai_status", sa.String(length=32), nullable=False),
            sa.Column("ai_findings_json", sa.Text(), nullable=True),
            sa.Column("ai_message", sa.Text(), nullable=True),
            sa.Column("review_status", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    insp3 = sa.inspect(bind)
    _ensure_index(insp3, "radiology_submissions", "ix_rad_sub_radiologist_created", ["assigned_radiologist_id", "created_at"])
    _ensure_index(insp3, "radiology_submissions", "ix_rad_sub_patient_created", ["patient_id", "created_at"])
    _ensure_index(insp3, "radiology_submissions", "ix_rad_sub_sha256", ["image_sha256"])

    if "radiology_reports" not in existing_tables:
        op.create_table(
            "radiology_reports",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "submission_id",
                sa.String(length=64),
                sa.ForeignKey("radiology_submissions.id", ondelete="CASCADE"),
                nullable=False,
                unique=True,
            ),
            sa.Column(
                "radiologist_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("confirmed_findings_json", sa.Text(), nullable=True),
            sa.Column("interpretation", sa.Text(), nullable=False),
            sa.Column("comments", sa.Text(), nullable=True),
            sa.Column("is_verified", sa.Boolean(), nullable=False),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("radiology_reports")
    op.drop_table("radiology_submissions")
    op.drop_table("radiology_case_authorizations")
    op.drop_table("doctor_technician_connections")
    op.drop_table("technician_profiles")
    op.drop_column("users", "is_active")
