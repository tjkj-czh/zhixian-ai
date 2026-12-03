"""baseline: V2.0 历史表结构（固定快照，已冻结）

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-02

本迁移在 2026-12-03 冻结：DDL 为 V2.0 baseline 的固定快照，不再依赖
运行时 ORM 元数据动态建表。未来 ORM 模型新增字段或表
（0002/0003/0004 及以后）不会影响本历史迁移的执行结果。

冻结时点为 0002 之前：不含 auth_session（0002）、voice 契约字段与
storage_cleanup_task（0003）、RBAC/日志/会员表（0004）——它们由各自迁移添加。
对已有库（tenant 已存在）仍为幂等空操作，与冻结前语义一致，不改动任何数据。
"""
from alembic import op
from sqlalchemy import inspect

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

# 固定 DDL 快照（PostgreSQL）。按外键依赖顺序排列；索引随表创建。
DDL = [
    "CREATE TABLE tenant (id VARCHAR(32) NOT NULL, name VARCHAR(120) NOT NULL, "
    "plan VARCHAR(40), created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id))",

    "CREATE TABLE sys_user (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "username VARCHAR(64) NOT NULL, email VARCHAR(120), display_name VARCHAR(64), "
    "password_hash VARCHAR(256) NOT NULL, role VARCHAR(20), is_active BOOLEAN, "
    "created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "CONSTRAINT uq_tenant_user UNIQUE (tenant_id, username), "
    "FOREIGN KEY(tenant_id) REFERENCES tenant (id))",
    "CREATE INDEX ix_sys_user_tenant_id ON sys_user (tenant_id)",
    "CREATE INDEX ix_sys_user_username ON sys_user (username)",

    "CREATE TABLE audit_log (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "actor_id VARCHAR(32), action VARCHAR(80), target VARCHAR(200), details JSON, "
    "created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id))",
    "CREATE INDEX ix_audit_log_tenant_id ON audit_log (tenant_id)",

    "CREATE TABLE model_capability (id VARCHAR(32) NOT NULL, model_id VARCHAR(80) NOT NULL, "
    "provider VARCHAR(40), base_url VARCHAR(300), capabilities JSON, weight_sha256 VARCHAR(64), "
    "license_id VARCHAR(40), health VARCHAR(20), enabled BOOLEAN, priority INTEGER, "
    "benchmark JSON, created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id))",
    "CREATE INDEX ix_model_capability_model_id ON model_capability (model_id)",

    "CREATE TABLE music_project (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, title VARCHAR(200), topic VARCHAR(40), "
    "head_version_id VARCHAR(32), revision INTEGER, status VARCHAR(20), "
    "created_at TIMESTAMP WITHOUT TIME ZONE, updated_at TIMESTAMP WITHOUT TIME ZONE, "
    "PRIMARY KEY (id), FOREIGN KEY(user_id) REFERENCES sys_user (id))",
    "CREATE INDEX ix_music_project_tenant_id ON music_project (tenant_id)",
    "CREATE INDEX ix_music_project_user_id ON music_project (user_id)",
    "CREATE INDEX ix_project_tenant_user ON music_project (tenant_id, user_id, created_at)",

    "CREATE TABLE quota_account (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, quota_type VARCHAR(30), balance FLOAT, used FLOAT, "
    "updated_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "FOREIGN KEY(user_id) REFERENCES sys_user (id))",
    "CREATE INDEX ix_quota_account_tenant_id ON quota_account (tenant_id)",

    "CREATE TABLE voice_profile (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, name VARCHAR(120), profile_version VARCHAR(20), "
    "source VARCHAR(20), min_midi FLOAT, max_midi FLOAT, voice_type VARCHAR(60), "
    "confidence FLOAT, features JSON, consent_scope JSON, "
    "created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "FOREIGN KEY(tenant_id) REFERENCES tenant (id), "
    "FOREIGN KEY(user_id) REFERENCES sys_user (id))",
    "CREATE INDEX ix_voice_profile_user_id ON voice_profile (user_id)",
    "CREATE INDEX ix_voice_profile_tenant_id ON voice_profile (tenant_id)",

    "CREATE TABLE music_version (id VARCHAR(32) NOT NULL, project_id VARCHAR(32) NOT NULL, "
    "version_no INTEGER NOT NULL, parent_ids JSON, manifest JSON, change_note TEXT, "
    "qc_status VARCHAR(20), created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "CONSTRAINT uq_project_version UNIQUE (project_id, version_no), "
    "FOREIGN KEY(project_id) REFERENCES music_project (id))",
    "CREATE INDEX ix_music_version_project_id ON music_version (project_id)",

    "CREATE TABLE agent_session (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, project_id VARCHAR(32), title VARCHAR(200), "
    "messages JSON, created_at TIMESTAMP WITHOUT TIME ZONE, "
    "updated_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "FOREIGN KEY(user_id) REFERENCES sys_user (id), "
    "FOREIGN KEY(project_id) REFERENCES music_project (id))",
    "CREATE INDEX ix_agent_session_tenant_id ON agent_session (tenant_id)",

    "CREATE TABLE task (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, project_id VARCHAR(32), task_type VARCHAR(40), "
    "state VARCHAR(30), progress FLOAT, idempotency_key VARCHAR(100), payload JSON, "
    "result JSON, error TEXT, events JSON, created_at TIMESTAMP WITHOUT TIME ZONE, "
    "updated_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "CONSTRAINT uq_tenant_idem UNIQUE (tenant_id, idempotency_key), "
    "FOREIGN KEY(user_id) REFERENCES sys_user (id), "
    "FOREIGN KEY(project_id) REFERENCES music_project (id))",
    "CREATE INDEX ix_task_tenant_id ON task (tenant_id)",

    "CREATE TABLE voice_sample (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "user_id VARCHAR(32) NOT NULL, profile_id VARCHAR(32), filename VARCHAR(300), "
    "storage_key VARCHAR(500), sha256 VARCHAR(64), duration FLOAT, quality_flags JSON, "
    "created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "FOREIGN KEY(user_id) REFERENCES sys_user (id), "
    "FOREIGN KEY(profile_id) REFERENCES voice_profile (id))",
    "CREATE INDEX ix_voice_sample_tenant_id ON voice_sample (tenant_id)",

    "CREATE TABLE music_asset (id VARCHAR(32) NOT NULL, tenant_id VARCHAR(32) NOT NULL, "
    "project_id VARCHAR(32), version_id VARCHAR(32), kind VARCHAR(30), "
    "storage_key VARCHAR(500), sha256 VARCHAR(64), size_bytes INTEGER, "
    "source_type VARCHAR(20), rights_id VARCHAR(32), "
    "created_at TIMESTAMP WITHOUT TIME ZONE, PRIMARY KEY (id), "
    "FOREIGN KEY(project_id) REFERENCES music_project (id), "
    "FOREIGN KEY(version_id) REFERENCES music_version (id))",
    "CREATE INDEX ix_music_asset_tenant_id ON music_asset (tenant_id)",
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    # 对已有库（tenant 已存在）幂等空操作，与冻结前语义一致
    if inspector.has_table("tenant"):
        return
    # 空库按固定 DDL 建表；不读取运行时 ORM metadata
    for statement in DDL:
        op.execute(statement)


def downgrade() -> None:
    # baseline 不做破坏性回退，避免误删业务数据
    pass
