"""Separate image providers and index cover tasks."""

from alembic import op
import sqlalchemy as sa

revision = "0011_cover_providers"
down_revision = "0010_llm_providers"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE llm_provider_config ADD COLUMN IF NOT EXISTS capability VARCHAR(12) NOT NULL DEFAULT 'chat'")
    op.execute(
        "UPDATE llm_provider_config SET capability = 'image', json_output = false, preferred = false "
        "WHERE capability = 'chat' AND lower(model) ~ '^(gpt-image|dall-e)(-|$)'"
    )
    op.create_index("ix_task_cover_claim", "task", ["created_at", "id"], if_not_exists=True,
                    postgresql_where=sa.text("task_type = 'cover' AND state IN ('QUEUED', 'RUNNING')"))


def downgrade():
    op.drop_index("ix_task_cover_claim", table_name="task")
    op.drop_column("llm_provider_config", "capability")
