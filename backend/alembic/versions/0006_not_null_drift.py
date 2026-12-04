"""迁移产物空值约束对齐真实库（P0-15 迁移完整性 / P0-09 同类漂移）

Revision ID: 0006_not_null_drift
Revises: 0005_confidence_nullable
Create Date: 2026-12-03

背景：以空库执行 0001→0005 得到的结构与实际运行库存在 57 处空值约束差异
（真实库为 NOT NULL，迁移建表为可空）。差异来自早期手工建库，迁移链未固化。
本迁移以真实库为准补齐约束，保证「迁移产物 == 运行库结构」。

幂等与安全：
- 仅当列为可空且表中不存在 NULL 行时执行 SET NOT NULL；存在历史 NULL 行
  时跳过并 RAISE NOTICE（不静默改数据、不阻断升级）。
- 重复执行安全。
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "0006_not_null_drift"
down_revision = "0005_confidence_nullable"
branch_labels = None
depends_on = None

# (表, 列)：真实库 NOT NULL / 迁移产物可空
COLUMNS = [
    ('agent_session', 'created_at'),
    ('agent_session', 'messages'),
    ('agent_session', 'title'),
    ('agent_session', 'updated_at'),
    ('audit_log', 'action'),
    ('audit_log', 'created_at'),
    ('audit_log', 'details'),
    ('model_capability', 'benchmark'),
    ('model_capability', 'capabilities'),
    ('model_capability', 'created_at'),
    ('model_capability', 'enabled'),
    ('model_capability', 'health'),
    ('model_capability', 'priority'),
    ('model_capability', 'provider'),
    ('music_asset', 'created_at'),
    ('music_asset', 'kind'),
    ('music_asset', 'size_bytes'),
    ('music_asset', 'source_type'),
    ('music_asset', 'storage_key'),
    ('music_project', 'created_at'),
    ('music_project', 'revision'),
    ('music_project', 'status'),
    ('music_project', 'title'),
    ('music_project', 'topic'),
    ('music_project', 'updated_at'),
    ('music_version', 'created_at'),
    ('music_version', 'manifest'),
    ('music_version', 'parent_ids'),
    ('music_version', 'qc_status'),
    ('quota_account', 'balance'),
    ('quota_account', 'quota_type'),
    ('quota_account', 'updated_at'),
    ('quota_account', 'used'),
    ('sys_user', 'created_at'),
    ('sys_user', 'is_active'),
    ('sys_user', 'role'),
    ('task', 'created_at'),
    ('task', 'events'),
    ('task', 'payload'),
    ('task', 'result'),
    ('task', 'state'),
    ('task', 'task_type'),
    ('task', 'updated_at'),
    ('tenant', 'created_at'),
    ('tenant', 'plan'),
    ('voice_profile', 'consent_scope'),
    ('voice_profile', 'created_at'),
    ('voice_profile', 'features'),
    ('voice_profile', 'max_midi'),
    ('voice_profile', 'min_midi'),
    ('voice_profile', 'name'),
    ('voice_profile', 'profile_version'),
    ('voice_profile', 'source'),
    ('voice_sample', 'created_at'),
    ('voice_sample', 'filename'),
    ('voice_sample', 'quality_flags'),
    ('voice_sample', 'storage_key')
]


def upgrade() -> None:
    for table, column in COLUMNS:
        op.execute(
            text(
                f"""
                DO $$
                DECLARE
                    nullable text;
                    nullcnt bigint;
                BEGIN
                    SELECT is_nullable INTO nullable
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = '{table}' AND column_name = '{column}';
                    IF nullable IS NULL OR nullable = 'NO' THEN
                        RETURN;
                    END IF;
                    EXECUTE format('SELECT count(*) FROM %I WHERE %I IS NULL', '{table}', '{column}') INTO nullcnt;
                    IF nullcnt > 0 THEN
                        RAISE WARNING 'Schema drift: {table}.{column} remains nullable (% historical NULL rows)', nullcnt;
                        RETURN;
                    END IF;
                    EXECUTE format('ALTER TABLE %I ALTER COLUMN %I SET NOT NULL', '{table}', '{column}');
                END $$;
                """
            )
        )


def downgrade() -> None:
    # 不回滚：约束与真实库一致，回滚会重新引入漂移
    pass
