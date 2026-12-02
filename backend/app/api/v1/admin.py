"""管理后台 API v1：模型 / 任务 / 用户 / 配额 / 审计 / 系统概览。

全部接口走 `require_admin`：统一校验 Token、服务端会话、用户存在、is_active、role=admin。
停用用户会同时撤销其全部会话，实现“停用即时生效”。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, require_admin, write_audit
from ...core.database import get_db
from ...domain.models import (
    AuthSession, User, Task, ModelCapability, QuotaAccount, AuditLog, MusicProject,
    VoiceProfile, MusicAsset, now, uid,
)
from ...gateways import llm_gateway

router = APIRouter(prefix="/admin", tags=["管理后台"])


def _revoke_user_sessions(db: Session, user_id: str, reason: str) -> None:
    db.query(AuthSession).filter(AuthSession.user_id == user_id,
                                 AuthSession.revoked_at.is_(None)) \
        .update({"revoked_at": now(), "revoked_reason": reason},
                synchronize_session=False)


@router.get("/overview")
def overview(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    return {
        "users": db.query(func.count(User.id)).scalar(),
        "projects": db.query(func.count(MusicProject.id)).scalar(),
        "voices": db.query(func.count(VoiceProfile.id)).scalar(),
        "tasks": db.query(func.count(Task.id)).scalar(),
        "assets": db.query(func.count(MusicAsset.id)).scalar(),
        "models": db.query(func.count(ModelCapability.id)).scalar(),
        "active_sessions": db.query(func.count(AuthSession.id)).filter(
            AuthSession.revoked_at.is_(None)).scalar(),
        "task_by_state": dict(db.query(Task.state, func.count(Task.id)).group_by(Task.state).all()),
        "llm_status": llm_gateway.status(),
    }


@router.get("/models")
def list_models(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(ModelCapability).order_by(ModelCapability.priority).all()
    return {"models": [{
        "id": m.id, "model_id": m.model_id, "provider": m.provider,
        "capabilities": m.capabilities or [], "health": m.health,
        "enabled": m.enabled, "priority": m.priority,
        "license_id": m.license_id, "benchmark": m.benchmark or {},
    } for m in items]}


@router.post("/models/probe")
def probe_model(data: dict, ctx: AuthContext = Depends(require_admin),
                db: Session = Depends(get_db)):
    model_id = str(data.get("model_id", "")).strip()
    if not model_id:
        raise HTTPException(400, "model_id 不能为空")
    m = db.query(ModelCapability).filter_by(model_id=model_id).first()
    if not m:
        m = ModelCapability(id=uid(), model_id=model_id, provider=data.get("provider", "custom"),
                            base_url=data.get("base_url"), capabilities=data.get("capabilities", ["chat"]))
        db.add(m)
    # 连通性检查：尝试一次最小 chat（无 Key 时标记 unavailable）
    try:
        if llm_gateway.available():
            llm_gateway.chat([{"role": "user", "content": "ping"}], max_tokens=8)
            m.health = "healthy"
        else:
            m.health = "unavailable"
    except Exception:
        m.health = "unhealthy"
    db.commit()
    return {"model_id": model_id, "health": m.health}


@router.post("/models/{model_id}/toggle")
def toggle_model(model_id: str, ctx: AuthContext = Depends(require_admin),
                 db: Session = Depends(get_db)):
    m = db.query(ModelCapability).filter_by(model_id=model_id).first()
    if not m:
        raise HTTPException(404, "模型不存在")
    m.enabled = not m.enabled
    db.commit()
    return {"model_id": model_id, "enabled": m.enabled}


@router.get("/tasks")
def list_tasks(state: str | None = None, limit: int = 50,
               ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Task)
    if state:
        q = q.filter_by(state=state)
    items = q.order_by(Task.created_at.desc()).limit(max(1, min(limit, 200))).all()
    return {"tasks": [{
        "id": t.id, "task_type": t.task_type, "state": t.state,
        "progress": t.progress, "error": t.error,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    } for t in items]}


@router.get("/users")
def list_users(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(User).order_by(User.created_at.desc()).all()
    return {"users": [{
        "id": u.id, "username": u.username, "display_name": u.display_name,
        "email": u.email, "role": u.role, "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    } for u in items]}


@router.post("/users/{target_id}/toggle")
def toggle_user(target_id: str, ctx: AuthContext = Depends(require_admin),
                db: Session = Depends(get_db)):
    if target_id == ctx.user_id:
        raise HTTPException(400, "不能停用当前登录的管理员账号")
    u = db.get(User, target_id)
    if not u:
        raise HTTPException(404, "用户不存在")
    u.is_active = not u.is_active
    if not u.is_active:
        _revoke_user_sessions(db, u.id, "account_disabled")
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.user_toggle", target=u.id,
                details={"is_active": u.is_active})
    db.commit()
    return {"id": target_id, "is_active": u.is_active}


@router.post("/users/{target_id}/role")
def set_role(target_id: str, data: dict, ctx: AuthContext = Depends(require_admin),
             db: Session = Depends(get_db)):
    role = str(data.get("role", "")).strip()
    if role not in ("user", "admin"):
        raise HTTPException(400, "角色只能是 user 或 admin")
    if target_id == ctx.user_id and role != "admin":
        raise HTTPException(400, "不能撤销自己的管理员权限")
    u = db.get(User, target_id)
    if not u:
        raise HTTPException(404, "用户不存在")
    u.role = role
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.user_role", target=u.id, details={"role": role})
    db.commit()
    return {"id": target_id, "role": role}


@router.get("/quotas")
def list_quotas(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(QuotaAccount).all()
    return {"quotas": [{
        "id": q.id, "user_id": q.user_id, "quota_type": q.quota_type,
        "balance": q.balance, "used": q.used,
    } for q in items]}


@router.get("/audit")
def list_audit(limit: int = 100, ctx: AuthContext = Depends(require_admin),
               db: Session = Depends(get_db)):
    items = db.query(AuditLog).order_by(AuditLog.created_at.desc()) \
        .limit(max(1, min(limit, 500))).all()
    return {"logs": [{
        "id": a.id, "actor_id": a.actor_id, "action": a.action,
        "target": a.target, "details": a.details or {},
        "created_at": a.created_at.isoformat() if a.created_at else None,
    } for a in items]}


@router.get("/costs")
def costs(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    total_used = db.query(func.sum(QuotaAccount.used)).scalar() or 0
    return {
        "total_tokens_used": total_used,
        "note": "计费基于实际可核对用量；无真实供应商账单时仅展示账本使用量，不虚构金额",
        "by_type": dict(db.query(QuotaAccount.quota_type, func.sum(QuotaAccount.used))
                        .group_by(QuotaAccount.quota_type).all()),
    }
