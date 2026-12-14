"""Store administrator-managed OpenAI-compatible providers."""

from alembic import op
import sqlalchemy as sa

revision = "0010_llm_providers"
down_revision = "0009_creation_queue"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "llm_provider_config",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("base_url", sa.String(300), nullable=False),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("model", sa.String(150), nullable=False),
        sa.Column("json_output", sa.Boolean(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("preferred", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.String(32), nullable=False),
        if_not_exists=True,
    )


def downgrade():
    op.drop_table("llm_provider_config")
