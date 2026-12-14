"""Index project creation queue and user task history."""

from alembic import op
import sqlalchemy as sa

revision = "0009_creation_queue"
down_revision = "0008_readiness_contract"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_task_creation_claim", "task", ["created_at", "id"],
                    if_not_exists=True,
                    postgresql_where=sa.text("task_type IN ('compose', 'revise') AND state IN ('QUEUED', 'RUNNING')"))
    op.create_index("ix_task_owner_history", "task", ["tenant_id", "user_id", "created_at", "id"],
                    if_not_exists=True)


def downgrade():
    op.drop_index("ix_task_owner_history", table_name="task")
    op.drop_index("ix_task_creation_claim", table_name="task")
