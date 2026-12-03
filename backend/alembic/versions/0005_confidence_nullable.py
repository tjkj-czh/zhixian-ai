"""voice_profile.confidence 历史库 NOT NULL 约束清除（P0-09）

Revision ID: 0005_confidence_nullable
Revises: 0004_rbac_membership
Create Date: 2026-12-03

背景：ORM 中 `confidence: Mapped[float | None]` 允许为空，迁移 0001 建表语句
`confidence FLOAT` 也允空；但早期手工建库的历史环境中该列残留 NOT NULL，
导致「无法确定置信度」的声纹写入失败（任务书 P0-09 点名的历史约束问题）。

策略：只在列确实为 NOT NULL 时执行 DROP NOT NULL（幂等，可重复执行），
不改动任何数据、不重建表。
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import inspect

revision = "0005_confidence_nullable"
down_revision = "0004_rbac_membership"
branch_labels = None
depends_on = None


def _column(table: str, name: str):
    insp = inspect(op.get_bind())
    if not insp.has_table(table):
        return None
    for col in insp.get_columns(table):
        if col["name"] == name:
            return col
    return None


def upgrade() -> None:
    col = _column("voice_profile", "confidence")
    if col is None:
        # 全新库由 0001 建表即为可空，无需处理
        return
    if col.get("nullable"):
        return
    op.execute("ALTER TABLE voice_profile ALTER COLUMN confidence DROP NOT NULL")


def downgrade() -> None:
    # 不回滚：历史库本就不应存在该约束，恢复 NOT NULL 会重新引入 P0-09 缺陷
    pass
