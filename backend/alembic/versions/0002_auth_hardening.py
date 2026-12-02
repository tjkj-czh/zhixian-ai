"""auth hardening: 服务端会话表 + 全局用户名唯一索引

Revision ID: 0002_auth_hardening
Revises: 0001_baseline
Create Date: 2026-12-02

迁移前检测历史重复用户名（大小写/空白差异），发现重复立即中止并提示人工处理，
不删除、不改写任何已有用户数据。
"""
import re

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

from app.domain.models import AuthSession

revision = "0002_auth_hardening"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None

INDEX_NAME = "ux_sys_user_username"


def _assert_no_duplicate_usernames(bind) -> None:
    rows = bind.execute(sa.text(
        "SELECT lower(trim(username)) AS uname, count(*) AS c "
        "FROM sys_user GROUP BY lower(trim(username)) HAVING count(*) > 1"
    )).fetchall()
    if rows:
        detail = ", ".join(f"{r[0]}({r[1]})" for r in rows[:10])
        raise RuntimeError(
            "检测到重复用户名，迁移已中止（未删除任何数据）："
            f"{detail}。请先人工合并或重命名后再执行 alembic upgrade head。"
        )


def _assert_username_charset(bind) -> None:
    """仅提示不合规的历史用户名，不阻塞迁移：登录时会按新规范规范化。"""
    rows = bind.execute(sa.text("SELECT username FROM sys_user")).fetchall()
    bad = [r[0] for r in rows if not re.fullmatch(r"[a-z0-9_\-\u4e00-\u9fa5.]{2,64}", r[0] or "")]
    if bad:
        print(f"[alembic] 提示：{len(bad)} 个历史用户名不在新规范字符集内，建议人工核对：{bad[:10]}")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table(AuthSession.__tablename__):
        AuthSession.__table__.create(bind=bind, checkfirst=True)

    _assert_no_duplicate_usernames(bind)
    _assert_username_charset(bind)

    indexes = {i["name"] for i in inspect(bind).get_indexes("sys_user")}
    if INDEX_NAME not in indexes:
        op.create_index(INDEX_NAME, "sys_user", ["username"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    indexes = {i["name"] for i in inspect(bind).get_indexes("sys_user")}
    if INDEX_NAME in indexes:
        op.drop_index(INDEX_NAME, table_name="sys_user")
    if inspect(bind).has_table(AuthSession.__tablename__):
        op.drop_table(AuthSession.__tablename__)
