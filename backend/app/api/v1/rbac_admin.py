"""管理后台：RBAC 角色/菜单、登录日志、操作日志、会员管理。

全部接口走 require_admin（统一校验 Token、服务端会话、用户存在、is_active、
角色与菜单权限），写操作额外校验细分权限点。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, require_admin, require_permission, write_audit
from ...core.database import get_db
from ...core.membership import adjust_user_level, confirm_order, ensure_member_seed
from ...core.rbac import resolve_roles, set_user_roles
from ...domain.models import (
    LoginLog, MemberLevel, MemberOrder, MemberSubscription, Menu, OperLog,
    Role, RoleMenu, User, UserRole,
)

router = APIRouter(prefix="/admin", tags=["管理后台·权限与会员"])


def _menu_payload(m: Menu) -> dict:
    return {
        "id": m.id, "parent_id": m.parent_id, "code": m.code, "name": m.name,
        "type": m.type, "perms": m.perms, "path": m.path, "icon": m.icon,
        "sort": m.sort, "visible": bool(m.visible),
    }


@router.get("/roles")
def list_roles(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(Role).order_by(Role.sort).all()
    counts = dict(db.query(RoleMenu.role_id, func.count(RoleMenu.menu_id))
                  .group_by(RoleMenu.role_id).all())
    users = dict(db.query(UserRole.role_id, func.count(UserRole.user_id))
                 .group_by(UserRole.role_id).all())
    return {"roles": [{
        "id": r.id, "code": r.code, "name": r.name, "description": r.description,
        "is_system": bool(r.is_system), "sort": r.sort,
        "menu_count": counts.get(r.id, 0), "user_count": users.get(r.id, 0),
    } for r in items]}


@router.get("/menus")
def list_menus(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(Menu).order_by(Menu.sort, Menu.code).all()
    return {"menus": [_menu_payload(m) for m in items]}


@router.get("/users/{user_id}/roles")
def get_user_roles(user_id: str, ctx: AuthContext = Depends(require_admin),
                   db: Session = Depends(get_db)):
    if not db.get(User, user_id):
        raise HTTPException(404, "用户不存在")
    return {"user_id": user_id, "roles": resolve_roles(db, user_id)}


@router.post("/users/{user_id}/roles")
def update_user_roles(user_id: str, data: dict,
                      ctx: AuthContext = Depends(require_permission("admin:user:role")),
                      db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    codes = [str(x) for x in (data.get("roles") or [])]
    if not codes:
        raise HTTPException(400, "角色列表不能为空")
    valid = set_user_roles(db, user_id, user.tenant_id, codes)
    if not valid:
        db.rollback()
        raise HTTPException(400, "角色不存在")
    # 同步 sys_user.role 供旧接口兼容（真实鉴权仍以 sys_user_role 为准）
    user.role = "admin" if any(c in ("admin", "super_admin") for c in valid) else "user"
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.user_roles", target=user_id, details={"roles": valid})
    db.commit()
    return {"user_id": user_id, "roles": valid}


@router.post("/roles/{role_id}/menus")
def update_role_menus(role_id: str, data: dict,
                      ctx: AuthContext = Depends(require_permission("admin:role:edit")),
                      db: Session = Depends(get_db)):
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(404, "角色不存在")
    codes = [str(x) for x in (data.get("menu_codes") or [])]
    menus = db.query(Menu).filter(Menu.code.in_(codes)).all() if codes else []
    db.query(RoleMenu).filter(RoleMenu.role_id == role_id).delete(synchronize_session=False)
    for menu in menus:
        db.add(RoleMenu(role_id=role_id, menu_id=menu.id))
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.role_menus", target=role_id,
                details={"menu_codes": [m.code for m in menus]})
    db.commit()
    return {"role_id": role_id, "menu_count": len(menus),
            "menu_codes": [m.code for m in menus]}


@router.get("/login-logs")
def login_logs(limit: int = 100, status_filter: str | None = None,
               ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(LoginLog)
    if status_filter:
        q = q.filter(LoginLog.status == status_filter)
    items = q.order_by(LoginLog.created_at.desc()).limit(max(1, min(limit, 500))).all()
    return {"logs": [{
        "id": x.id, "username": x.username, "user_id": x.user_id,
        "ip": x.ip, "user_agent": x.user_agent, "status": x.status,
        "reason": x.reason, "created_at": x.created_at.isoformat() if x.created_at else None,
    } for x in items], "total": db.query(func.count(LoginLog.id)).scalar()}


@router.get("/oper-logs")
def oper_logs(limit: int = 100, user_id: str | None = None,
              ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(OperLog)
    if user_id:
        q = q.filter(OperLog.user_id == user_id)
    items = q.order_by(OperLog.created_at.desc()).limit(max(1, min(limit, 500))).all()
    return {"logs": [{
        "id": x.id, "user_id": x.user_id, "tenant_id": x.tenant_id,
        "module": x.module, "action": x.action, "method": x.method,
        "path": x.path, "status_code": x.status_code, "success": bool(x.success),
        "ip": x.ip, "duration_ms": x.duration_ms,
        "created_at": x.created_at.isoformat() if x.created_at else None,
    } for x in items], "total": db.query(func.count(OperLog.id)).scalar()}


@router.get("/members/levels")
def member_levels(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    ensure_member_seed(db)
    items = db.query(MemberLevel).order_by(MemberLevel.sort).all()
    return {"levels": [{
        "id": x.id, "code": x.code, "name": x.name, "price_cents": x.price_cents,
        "period_days": x.period_days, "benefits": x.benefits or [],
        "quota_tokens": x.quota_tokens, "enabled": bool(x.enabled),
    } for x in items]}


@router.get("/members/subscriptions")
def member_subscriptions(limit: int = 100, ctx: AuthContext = Depends(require_admin),
                         db: Session = Depends(get_db)):
    items = db.query(MemberSubscription).order_by(MemberSubscription.created_at.desc()) \
        .limit(max(1, min(limit, 500))).all()
    levels = {x.id: x for x in db.query(MemberLevel).all()}
    users = {x.id: x for x in db.query(User).all()}
    return {"subscriptions": [{
        "id": x.id, "user_id": x.user_id,
        "username": users[x.user_id].username if x.user_id in users else None,
        "level_code": levels[x.level_id].code if x.level_id in levels else None,
        "status": x.status, "start_at": x.start_at.isoformat() if x.start_at else None,
        "end_at": x.end_at.isoformat() if x.end_at else None,
    } for x in items]}


@router.get("/members/orders")
def member_orders(limit: int = 100, ctx: AuthContext = Depends(require_admin),
                  db: Session = Depends(get_db)):
    items = db.query(MemberOrder, User.username).join(User, User.id == MemberOrder.user_id) \
        .order_by(MemberOrder.created_at.desc(), MemberOrder.id.desc()) \
        .limit(max(1, min(limit, 500))).all()
    return {"orders": [{
        "id": x.id, "out_trade_no": x.out_trade_no, "user_id": x.user_id,
        "username": username,
        "amount_cents": x.amount_cents, "status": x.status,
        "paid_at": x.paid_at.isoformat() if x.paid_at else None,
        "created_at": x.created_at.isoformat() if x.created_at else None,
    } for x, username in items]}


@router.post("/members/orders/{order_id}/confirm")
def confirm_member_order(order_id: str,
                         ctx: AuthContext = Depends(require_permission("admin:member:edit")),
                         db: Session = Depends(get_db)):
    try:
        order = confirm_order(db, order_id)
        write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                    action="admin.member_order_confirm", target=order_id,
                    details={"note": "离线人工确认，未接支付网关"})
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    return {"id": order.id, "status": order.status,
            "note": "订单已确认；项目尚未接入支付网关，此处为离线人工确认"}


@router.post("/members/users/{user_id}/level")
def set_member_level(user_id: str, data: dict,
                     ctx: AuthContext = Depends(require_permission("admin:member:edit")),
                     db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    code = str(data.get("level_code", "")).strip()
    try:
        adjust_user_level(db, user_id, user.tenant_id, code)
        write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                    action="admin.member_level", target=user_id, details={"level_code": code})
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    return {"user_id": user_id, "level_code": code}
