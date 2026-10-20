"""Add encrypted TOTP MFA state for administrators.

Revision ID: 0007_admin_totp_mfa
Revises: 0006_password_recovery
Create Date: 2026-10-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0007_admin_totp_mfa"
down_revision = "0006_password_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfa_secret_encrypted", sa.String(length=256), nullable=True))
    op.add_column("users", sa.Column("mfa_last_totp_step", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "mfa_last_totp_step")
    op.drop_column("users", "mfa_secret_encrypted")
