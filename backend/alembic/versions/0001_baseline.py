"""baseline: 现有 V2.0 领域模型

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-02

对已有库（历史上由 create_all 建表）为幂等空操作；对空库按当前 metadata 建全表，
保证 `alembic upgrade head` 在两种库上都能跑通。
"""
from alembic import op
from sqlalchemy import inspect

from app.core.database import Base
from app.domain import models  # noqa: F401  注册全部表

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("tenant"):
        return
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    # baseline 不做破坏性回退，避免误删业务数据
    pass
