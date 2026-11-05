"""Provision the private profile photo bucket in Supabase Storage.

Revision ID: 0021_profile_photo_bucket
Revises: 0020_profile_photos
"""

from alembic import op
import sqlalchemy as sa


revision = "0021_profile_photo_bucket"
down_revision = "0020_profile_photos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Supabase Storage is only present on PostgreSQL deployments. Keep local
    # SQLite migration runs usable without a storage schema.
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(sa.text("""
        INSERT INTO storage.buckets
            (id, name, public, file_size_limit, allowed_mime_types)
        VALUES
            ('profile-photos', 'profile-photos', false, 1048576, ARRAY['image/jpeg']::text[])
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            public = false,
            file_size_limit = EXCLUDED.file_size_limit,
            allowed_mime_types = EXCLUDED.allowed_mime_types
    """))


def downgrade() -> None:
    # Preserve uploaded objects. Remove the bucket manually only after the
    # feature is retired and its contents have been handled.
    pass
