"""User preferences, appointment proposals, message receipts, and delivery metrics."""

from alembic import op
import sqlalchemy as sa

revision = "0017_user_experience"
down_revision = "0016_appointment_reminders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "appointments",
        sa.Column("proposed_starts_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "appointments",
        sa.Column("proposed_ends_at", sa.DateTime(timezone=True), nullable=True),
    )
    _ensure_reschedule_requester()
    op.add_column("appointments", sa.Column("schedule_version", sa.Integer(), nullable=False, server_default="0"))
    with op.batch_alter_table("appointment_reminders") as batch:
        batch.add_column(sa.Column("schedule_version", sa.Integer(), nullable=False, server_default="0"))
        batch.drop_constraint("uq_appointment_reminder_recipient_lead", type_="unique")
        batch.create_unique_constraint(
            "uq_appointment_reminder_recipient_lead",
            ["appointment_id", "user_id", "minutes_before", "schedule_version"],
        )
    with op.batch_alter_table("chat_messages") as batch:
        batch.add_column(sa.Column("attachment_document_id", sa.String(64), nullable=True))
        batch.create_foreign_key(
            "fk_chat_messages_attachment_document",
            "medical_record_documents",
            ["attachment_document_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.add_column(sa.Column("read_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("locale", sa.String(8), nullable=False, server_default="en"),
        sa.Column("large_text", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("high_contrast", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("appointment_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("message_notifications_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("push_notifications_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event", sa.String(80), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notification_deliveries_status_created", "notification_deliveries", ["status", "created_at"])

    # The API uses a trusted server-side PostgreSQL connection. Keep these
    # internal tables unavailable to Supabase client roles; server-side access
    # remains governed by the application authorization layer.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE public.notification_deliveries ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE public.user_preferences FROM anon, authenticated")
        op.execute("REVOKE ALL ON TABLE public.notification_deliveries FROM anon, authenticated")


def _ensure_reschedule_requester() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {
        column["name"] for column in inspector.get_columns("appointments")
    }
    requester_foreign_key = next(
        (
            foreign_key
            for foreign_key in inspector.get_foreign_keys("appointments")
            if foreign_key.get("name") == "fk_appointments_reschedule_requester"
        ),
        None,
    )
    if requester_foreign_key is not None and not (
        requester_foreign_key.get("constrained_columns")
        == ["reschedule_requested_by_user_id"]
        and requester_foreign_key.get("referred_table") == "users"
        and requester_foreign_key.get("referred_columns") == ["id"]
        and requester_foreign_key.get("options", {}).get("ondelete") == "SET NULL"
    ):
        raise RuntimeError(
            "Existing reschedule requester foreign key has an unexpected definition."
        )

    with op.batch_alter_table("appointments") as batch:
        if "reschedule_requested_by_user_id" not in columns:
            batch.add_column(
                sa.Column(
                    "reschedule_requested_by_user_id", sa.String(64), nullable=True
                )
            )
        if requester_foreign_key is None:
            batch.create_foreign_key(
                "fk_appointments_reschedule_requester",
                "users",
                ["reschedule_requested_by_user_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    op.drop_index("ix_notification_deliveries_status_created", table_name="notification_deliveries")
    op.drop_table("notification_deliveries")
    op.drop_table("user_preferences")
    with op.batch_alter_table("chat_messages") as batch:
        batch.drop_column("read_at")
        batch.drop_constraint("fk_chat_messages_attachment_document", type_="foreignkey")
        batch.drop_column("attachment_document_id")
    op.drop_column("appointments", "proposed_ends_at")
    op.drop_column("appointments", "proposed_starts_at")
    with op.batch_alter_table("appointments") as batch:
        batch.drop_constraint("fk_appointments_reschedule_requester", type_="foreignkey")
        batch.drop_column("reschedule_requested_by_user_id")
    op.drop_column("appointments", "schedule_version")
    with op.batch_alter_table("appointment_reminders") as batch:
        batch.drop_constraint("uq_appointment_reminder_recipient_lead", type_="unique")
        batch.drop_column("schedule_version")
        batch.create_unique_constraint(
            "uq_appointment_reminder_recipient_lead",
            ["appointment_id", "user_id", "minutes_before"],
        )
