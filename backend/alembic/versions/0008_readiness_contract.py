"""Backfill defined defaults before enforcing application schema requirements."""

from alembic import op

revision = "0008_readiness_contract"
down_revision = "0007_cleanup_schedule"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE voice_profile SET data_quality = '{}' WHERE data_quality IS NULL")
    op.execute("ALTER TABLE voice_profile ALTER COLUMN data_quality SET NOT NULL")
    op.execute("UPDATE storage_cleanup_task SET created_at = COALESCE(updated_at, timezone('utc', now())) WHERE created_at IS NULL")
    op.execute("UPDATE storage_cleanup_task SET updated_at = created_at WHERE updated_at IS NULL")
    op.execute("ALTER TABLE storage_cleanup_task ALTER COLUMN created_at SET NOT NULL, ALTER COLUMN updated_at SET NOT NULL")


def downgrade():
    op.execute("ALTER TABLE storage_cleanup_task ALTER COLUMN created_at DROP NOT NULL, ALTER COLUMN updated_at DROP NOT NULL")
    op.execute("ALTER TABLE voice_profile ALTER COLUMN data_quality DROP NOT NULL")

