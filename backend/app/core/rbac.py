"""RBAC 初始化与权限解析。

- 角色：super_admin / admin / user / member
- 菜单权限：sys_menu.perms（如 admin:user:list）
- 关系：sys_user_role / sys_role_menu
启动时幂等补齐系统角色与菜单，不覆盖管理员已有配置。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..domain.models import Menu, Role, RoleMenu, User, UserRole, uid

# (code, parent_code, name, type, perms, path, icon, sort)
MENU_SEED: list[tuple[str, str | None, str, str, str | None, str | None, str | None, int]] = [
    ("user:home", None, "首页", "C", "user:home", "/home", "home", 10),
    ("user:create", None, "AI 创作", "C", "user:create", "/create", "music", 20),
    ("user:voice", None, "声音测评", "C", "user:voice", "/voice-lab", "mic", 30),
    ("user:library", None, "音乐库", "C", "user:library", "/my-music", "folder", 40),
    ("user:discover", None, "作品广场", "C", "user:discover", "/discover", "grid", 50),
    ("user:works", None, "我的作品", "C", "user:works", "/works", "pen", 60),
    ("user:membership", None, "会员中心", "C", "user:membership", "/membership", "spark", 70),
    ("user:account", None, "个人中心", "C", "user:account", "/account", "user", 80),

    ("admin", None, "运营管理", "M", None, "/admin", "chart", 100),
    ("admin:overview", "admin", "运营总览", "C", "admin:overview", "/admin", "chart", 110),
    ("admin:users", "admin", "用户管理", "C", "admin:user:list", "/admin/users", "user", 120),
    ("admin:roles", "admin", "角色权限", "C", "admin:role:list", "/admin/roles", "lock", 130),
    ("admin:models", "admin", "模型管理", "C", "admin:model:list", "/admin/models", "cpu", 140),
    ("admin:jobs", "admin", "任务监控", "C", "admin:task:list", "/admin/jobs", "list", 150),
    ("admin:costs", "admin", "财务与成本", "C", "admin:cost:view", "/admin/costs", "chart", 160),
    ("admin:members", "admin", "会员管理", "C", "admin:member:list", "/admin/members", "spark", 170),
    ("admin:logs", "admin", "日志审计", "C", "admin:log:list", "/admin/logs", "clock", 180),
    ("admin:system", "admin", "系统设置", "C", "admin:system:view", "/admin/system", "settings", 190),

    ("admin:user:toggle", "admin:users", "停用/启用用户", "F", "admin:user:toggle", None, None, 201),
    ("admin:user:role", "admin:users", "分配角色", "F", "admin:user:role", None, None, 202),
    ("admin:role:edit", "admin:roles", "编辑角色权限", "F", "admin:role:edit", None, None, 203),
    ("admin:model:toggle", "admin:models", "启停模型", "F", "admin:model:toggle", None, None, 204),
    ("admin:member:edit", "admin:members", "调整会员", "F", "admin:member:edit", None, None, 205),
    ("admin:log:export", "admin:logs", "导出日志", "F", "admin:log:export", None, None, 206),
]

ROLE_SEED: list[tuple[str, str, str, bool, int]] = [
    ("super_admin", "超级管理员", "拥有全部权限，不受菜单限制", True, 10),
    ("admin", "运营管理员", "运营后台全部功能", True, 20),
    ("user", "普通用户", "创作、声音、作品与个人中心", True, 30),
    ("member", "会员用户", "普通用户权限 + 会员中心", True, 40),
]

USER_MENU_CODES = {
    "user:home", "user:create", "user:voice", "user:library",
    "user:discover", "user:works", "user:account",
}
ADMIN_MENU_CODES = {c for c, *_ in MENU_SEED if c == "admin" or c.startswith("admin:")}

# None 表示该角色拥有全部菜单
ROLE_GRANTS: dict[str, set[str] | None] = {
    "super_admin": None,
    "admin": ADMIN_MENU_CODES | USER_MENU_CODES | {"user:membership"},
    "user": USER_MENU_CODES,
    "member": USER_MENU_CODES | {"user:membership"},
}


def ensure_rbac_seed(db: Session) -> None:
    """幂等补齐系统角色/菜单/授权关系，不覆盖管理员已有配置。"""
    menus: dict[str, Menu] = {m.code: m for m in db.query(Menu).all()}
    created = False
    for code, parent_code, name, mtype, perms, path, icon, sort in MENU_SEED:
        if code in menus:
            continue
        menu = Menu(id=uid(), code=code, name=name, type=mtype, perms=perms,
                    path=path, icon=icon, sort=sort, visible=True)
        db.add(menu)
        db.flush()
        menus[code] = menu
        created = True
    # 二级补齐 parent_id（父节点可能后插入）
    for code, parent_code, *_ in MENU_SEED:
        if parent_code and code in menus and menus[code].parent_id is None and parent_code in menus:
            menus[code].parent_id = menus[parent_code].id
            created = True

    roles: dict[str, Role] = {r.code: r for r in db.query(Role).all()}
    for code, name, desc, is_system, sort in ROLE_SEED:
        if code not in roles:
            role = Role(id=uid(), code=code, name=name, description=desc,
                        is_system=is_system, sort=sort)
            db.add(role)
            db.flush()
            roles[code] = role
            created = True

    for role_code, codes in ROLE_GRANTS.items():
        role = roles.get(role_code)
        if not role:
            continue
        wanted = set(menus) if codes is None else codes
        existing = {rm.menu_id for rm in db.query(RoleMenu).filter(RoleMenu.role_id == role.id).all()}
        for code in wanted:
            menu = menus.get(code)
            if not menu or menu.id in existing:
                continue
            db.add(RoleMenu(role_id=role.id, menu_id=menu.id))
            created = True
    if created:
        db.commit()
    else:
        db.rollback()


def backfill_user_roles(db: Session) -> None:
    """给历史用户补角色关系：role=admin 的用户挂 admin，其余挂 user。幂等。"""
    user_role = db.query(Role).filter(Role.code == "user").first()
    admin_role = db.query(Role).filter(Role.code == "admin").first()
    if not user_role:
        return
    existing = {r[0] for r in db.query(UserRole.user_id).all()}
    created = False
    for user_id, tenant_id, legacy_role in db.query(User.id, User.tenant_id, User.role).all():
        if user_id in existing:
            continue
        role = admin_role if (legacy_role == "admin" and admin_role) else user_role
        db.add(UserRole(user_id=user_id, role_id=role.id, tenant_id=tenant_id))
        created = True
    if created:
        db.commit()
    else:
        db.rollback()


def resolve_roles(db: Session, user_id: str) -> list[str]:
    rows = db.query(Role.code).join(UserRole, UserRole.role_id == Role.id) \
        .filter(UserRole.user_id == user_id).all()
    return [r[0] for r in rows]


def resolve_permissions(db: Session, user_id: str) -> set[str]:
    rows = db.query(Menu.perms).join(RoleMenu, RoleMenu.menu_id == Menu.id) \
        .join(UserRole, UserRole.role_id == RoleMenu.role_id) \
        .filter(UserRole.user_id == user_id, Menu.perms.isnot(None)).all()
    return {r[0] for r in rows if r[0]}


def resolve_menu_codes(db: Session, user_id: str) -> list[str]:
    rows = db.query(Menu.code).join(RoleMenu, RoleMenu.menu_id == Menu.id) \
        .join(UserRole, UserRole.role_id == RoleMenu.role_id) \
        .filter(UserRole.user_id == user_id, Menu.visible.is_(True)).distinct().all()
    return [r[0] for r in rows]


def assign_role(db: Session, user_id: str, tenant_id: str, role_code: str) -> None:
    role = db.query(Role).filter(Role.code == role_code).first()
    if not role:
        return
    exists = db.query(UserRole).filter_by(user_id=user_id, role_id=role.id).first()
    if not exists:
        db.add(UserRole(user_id=user_id, role_id=role.id, tenant_id=tenant_id))


def set_user_roles(db: Session, user_id: str, tenant_id: str, role_codes: list[str]) -> list[str]:
    roles = db.query(Role).filter(Role.code.in_(role_codes)).all()
    valid = [r.code for r in roles]
    db.query(UserRole).filter(UserRole.user_id == user_id).delete(synchronize_session=False)
    for role in roles:
        db.add(UserRole(user_id=user_id, role_id=role.id, tenant_id=tenant_id))
    return valid
