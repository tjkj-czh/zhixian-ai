"""voice profile contract v2 + 存储清理任务

Revision ID: 0003_voice_contract
Revises: 0002_auth_hardening
Create Date: 2026-12-02

幂等：列/索引/表存在即跳过，可在历史库与新库上重复执行。
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "0003_voice_contract"
down_revision = "0002_auth_hardening"
branch_labels = None
depends_on = None

COLUMNS = {
    "measurement_source": sa.String(32),
    "algorithm_version": sa.String(40),
    "comfort_min_midi": sa.Float(),
    "comfort_max_midi": sa.Float(),
    "data_quality": sa.JSON(),
    "measured_at": sa.DateTime(),
    "assessed_at": sa.DateTime(),
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if inspector.has_table("voice_profile"):
        existing = {c["name"] for c in inspector.get_columns("voice_profile")}
        for name, type_ in COLUMNS.items():
            if name not in existing:
                op.add_column("voice_profile", sa.Column(name, type_, nullable=True))

        # 历史数据补 measurement_source，便于前端区分来源
        op.execute(
            "UPDATE voice_profile SET measurement_source = "
            "CASE WHEN source = 'test' THEN 'manual_assessment' ELSE 'uploaded_audio' END "
            "WHERE measurement_source IS NULL"
        )

    if inspector.has_table("voice_sample"):
        indexes = {i["name"] for i in inspect(bind).get_indexes("voice_sample")}
        if "ix_voice_sample_sha256" not in indexes:
            op.create_index("ix_voice_sample_sha256", "voice_sample", ["sha256"])

    if not inspect(bind).has_table("storage_cleanup_task"):
        op.create_table(
            "storage_cleanup_task",
            sa.Column("id", sa.String(32), primary_key=True),
            sa.Column("tenant_id", sa.String(32), nullable=False),
            sa.Column("user_id", sa.String(32), nullable=True),
            sa.Column("storage_key", sa.String(500), nullable=False),
            sa.Column("reason", sa.String(60), nullable=False, server_default="delete_profile"),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_error", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_storage_cleanup_task_tenant_id", "storage_cleanup_task", ["tenant_id"])
        op.create_index("ix_storage_cleanup_task_status", "storage_cleanup_task", ["status"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("storage_cleanup_task"):
        op.drop_table("storage_cleanup_task")
    if inspector.has_table("voice_profile"):
        existing = {c["name"] for c in inspector.get_columns("voice_profile")}
        for name in COLUMNS:
            if name in existing:
                op.drop_column("voice_profile", name)
