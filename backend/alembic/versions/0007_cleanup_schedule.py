"""Persist the audio storage cleanup retry schedule."""

import sqlalchemy as sa
from alembic import op

revision = "0007_cleanup_schedule"
down_revision = "0006_not_null_drift"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("storage_cleanup_task", sa.Column(
        "next_attempt_at", sa.DateTime(), nullable=False,
        server_default=sa.text("timezone('utc', now())")), if_not_exists=True)
    op.create_index("ix_storage_cleanup_due", "storage_cleanup_task", ["status", "next_attempt_at"], if_not_exists=True)


def downgrade():
    op.drop_index("ix_storage_cleanup_due", table_name="storage_cleanup_task")
    op.drop_column("storage_cleanup_task", "next_attempt_at")

