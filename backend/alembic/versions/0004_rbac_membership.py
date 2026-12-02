"""rbac, logs & membership: 标准权限体系 / 登录操作日志 / 会员表 + 种子 + 历史数据回填

Revision ID: 0004_rbac_membership
Revises: 0003_voice_contract
Create Date: 2026-12-02

幂等：表已存在则跳过；种子用 ON CONFLICT DO NOTHING，不覆盖管理员已有配置；
历史 sys_user 自动补角色与免费会员订阅，不删除、不改写任何已有用户数据。
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

from app.core.membership import MEMBER_LEVEL_SEED
from app.core.rbac import MENU_SEED, ROLE_GRANTS, ROLE_SEED
from app.domain import models

revision = "0004_rbac_membership"
down_revision = "0003_voice_contract"
branch_labels = None
depends_on = None

# 按外键依赖顺序创建
TABLES = [
    models.Role, models.Menu, models.RoleMenu, models.UserRole,
    models.LoginLog, models.OperLog,
    models.MemberLevel, models.MemberSubscription, models.MemberOrder,
]


def upgrade() -> None:
    bind = op.get_bind()
    for model in TABLES:
        if not inspect(bind).has_table(model.__tablename__):
            model.__table__.create(bind=bind, checkfirst=True)

    # 角色种子
    for code, name, desc, is_system, sort in ROLE_SEED:
        bind.execute(sa.text(
            "INSERT INTO sys_role (id, code, name, description, is_system, sort, created_at) "
            "VALUES (:id, :code, :name, :desc, :is_system, :sort, now()) "
            "ON CONFLICT (code) DO NOTHING"
        ), {"id": f"role_{code}", "code": code, "name": name, "desc": desc,
            "is_system": is_system, "sort": sort})

    # 菜单种子（先不写 parent_id）
    for code, _parent, name, mtype, perms, path, icon, sort in MENU_SEED:
        bind.execute(sa.text(
            "INSERT INTO sys_menu "
            "(id, code, name, type, perms, path, icon, sort, visible, created_at) "
            "VALUES (:id, :code, :name, :type, :perms, :path, :icon, :sort, true, now()) "
            "ON CONFLICT (code) DO NOTHING"
        ), {"id": f"menu_{code}", "code": code, "name": name, "type": mtype,
            "perms": perms, "path": path, "icon": icon, "sort": sort})

    # 二级菜单挂父节点
    for code, parent_code, *_ in MENU_SEED:
        if parent_code:
            bind.execute(sa.text(
                "UPDATE sys_menu m SET parent_id = p.id FROM sys_menu p "
                "WHERE m.code = :code AND p.code = :parent AND m.parent_id IS NULL"
            ), {"code": code, "parent": parent_code})

    # 角色-菜单授权
    for role_code, codes in ROLE_GRANTS.items():
        if codes is None:
            bind.execute(sa.text(
                "INSERT INTO sys_role_menu (role_id, menu_id) "
                "SELECT r.id, m.id FROM sys_role r CROSS JOIN sys_menu m "
                "WHERE r.code = :rc ON CONFLICT DO NOTHING"
            ), {"rc": role_code})
        else:
            for menu_code in codes:
                bind.execute(sa.text(
                    "INSERT INTO sys_role_menu (role_id, menu_id) "
                    "SELECT r.id, m.id FROM sys_role r CROSS JOIN sys_menu m "
                    "WHERE r.code = :rc AND m.code = :mc ON CONFLICT DO NOTHING"
                ), {"rc": role_code, "mc": menu_code})

    # 历史用户补角色（role=admin → admin，其余 → user），已存在的不动
    bind.execute(sa.text(
        "INSERT INTO sys_user_role (user_id, role_id, tenant_id, created_at) "
        "SELECT u.id, r.id, u.tenant_id, now() FROM sys_user u JOIN sys_role r "
        "  ON r.code = CASE WHEN u.role = 'admin' THEN 'admin' ELSE 'user' END "
        "WHERE NOT EXISTS (SELECT 1 FROM sys_user_role ur WHERE ur.user_id = u.id) "
        "ON CONFLICT DO NOTHING"
    ))

    # 会员等级种子
    for code, name, price, days, benefits, tokens, compose, sort in MEMBER_LEVEL_SEED:
        bind.execute(sa.text(
            "INSERT INTO mem_level "
            "(id, code, name, price_cents, period_days, benefits, quota_tokens, "
            " quota_compose, sort, enabled, created_at) "
            "VALUES (:id, :code, :name, :price, :days, CAST(:benefits AS JSONB), "
            "        :tokens, :compose, :sort, true, now()) "
            "ON CONFLICT (code) DO NOTHING"
        ), {"id": f"level_{code}", "code": code, "name": name, "price": price,
            "days": days, "benefits": json.dumps(benefits, ensure_ascii=False),
            "tokens": tokens, "compose": compose, "sort": sort})

    # 历史用户补免费会员订阅（幂等 ID 由 md5 派生，不超 32 位）
    bind.execute(sa.text(
        "INSERT INTO mem_subscription "
        "(id, tenant_id, user_id, level_id, status, start_at, end_at, auto_renew, created_at, updated_at) "
        "SELECT substring(md5('free:' || u.id), 1, 32), u.tenant_id, u.id, l.id, 'active', "
        "       now(), now() + (l.period_days || ' days')::interval, false, now(), now() "
        "FROM sys_user u CROSS JOIN mem_level l "
        "WHERE l.code = 'free' AND NOT EXISTS ("
        "  SELECT 1 FROM mem_subscription s WHERE s.user_id = u.id AND s.status = 'active') "
        "ON CONFLICT (id) DO NOTHING"
    ))


def downgrade() -> None:
    bind = op.get_bind()
    # 逆序删除，避免外键依赖；会清除权限/日志/会员数据，仅用于回退环境
    for model in reversed(TABLES):
        if inspect(bind).has_table(model.__tablename__):
            op.drop_table(model.__tablename__)
