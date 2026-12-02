"""管理后台 API v1：模型 / 任务 / 用户 / 配额 / 审计 / 系统概览。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import get_current_user_id
from ...domain.models import (
    User, Task, ModelCapability, QuotaAccount, AuditLog, MusicProject,
    VoiceProfile, MusicAsset, uid,
)
from ...gateways import llm_gateway

router = APIRouter(prefix="/admin", tags=["管理后台"])


def _require_admin(user_id: str, db: Session) -> User:
    user = db.query(User).get(user_id)
    if not user or user.role != "admin":
        raise HTTPException(403, "需要管理员权限")
    return user


@router.get("/overview")
def overview(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    return {
        "users": db.query(func.count(User.id)).scalar(),
        "projects": db.query(func.count(MusicProject.id)).scalar(),
        "voices": db.query(func.count(VoiceProfile.id)).scalar(),
        "tasks": db.query(func.count(Task.id)).scalar(),
        "assets": db.query(func.count(MusicAsset.id)).scalar(),
        "models": db.query(func.count(ModelCapability.id)).scalar(),
        "task_by_state": dict(db.query(Task.state, func.count(Task.id)).group_by(Task.state).all()),
        "llm_status": llm_gateway.status(),
    }


@router.get("/models")
def list_models(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    items = db.query(ModelCapability).order_by(ModelCapability.priority).all()
    return {"models": [{
        "id": m.id, "model_id": m.model_id, "provider": m.provider,
        "capabilities": m.capabilities or [], "health": m.health,
        "enabled": m.enabled, "priority": m.priority,
        "license_id": m.license_id, "benchmark": m.benchmark or {},
    } for m in items]}


@router.post("/models/probe")
def probe_model(data: dict, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    model_id = data.get("model_id", "")
    m = db.query(ModelCapability).filter_by(model_id=model_id).first()
    if not m:
        m = ModelCapability(id=uid(), model_id=model_id, provider=data.get("provider", "custom"),
                            base_url=data.get("base_url"), capabilities=data.get("capabilities", ["chat"]))
        db.add(m)
    # 连通性检查：尝试一次最小 chat（无 Key 时标记 unknown）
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
def toggle_model(model_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    m = db.query(ModelCapability).filter_by(model_id=model_id).first()
    if not m:
        raise HTTPException(404, "模型不存在")
    m.enabled = not m.enabled
    db.commit()
    return {"model_id": model_id, "enabled": m.enabled}


@router.get("/tasks")
def list_tasks(state: str | None = None, limit: int = 50,
               user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    q = db.query(Task)
    if state:
        q = q.filter_by(state=state)
    items = q.order_by(Task.created_at.desc()).limit(min(limit, 200)).all()
    return {"tasks": [{
        "id": t.id, "task_type": t.task_type, "state": t.state,
        "progress": t.progress, "error": t.error,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    } for t in items]}


@router.get("/users")
def list_users(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    items = db.query(User).order_by(User.created_at.desc()).all()
    return {"users": [{
        "id": u.id, "username": u.username, "display_name": u.display_name,
        "email": u.email, "role": u.role, "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    } for u in items]}


@router.post("/users/{target_id}/toggle")
def toggle_user(target_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    u = db.query(User).get(target_id)
    if not u:
        raise HTTPException(404, "用户不存在")
    u.is_active = not u.is_active
    db.commit()
    return {"id": target_id, "is_active": u.is_active}


@router.get("/quotas")
def list_quotas(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    items = db.query(QuotaAccount).all()
    return {"quotas": [{
        "id": q.id, "user_id": q.user_id, "quota_type": q.quota_type,
        "balance": q.balance, "used": q.used,
    } for q in items]}


@router.get("/audit")
def list_audit(limit: int = 100, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    items = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all()
    return {"logs": [{
        "id": a.id, "actor_id": a.actor_id, "action": a.action,
        "target": a.target, "details": a.details or {},
        "created_at": a.created_at.isoformat() if a.created_at else None,
    } for a in items]}


@router.get("/costs")
def costs(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    _require_admin(user_id, db)
    total_used = db.query(func.sum(QuotaAccount.used)).scalar() or 0
    return {
        "total_tokens_used": total_used,
        "note": "计费基于实际可核对用量；无真实供应商账单时仅展示账本使用量，不虚构金额",
        "by_type": dict(db.query(QuotaAccount.quota_type, func.sum(QuotaAccount.used)).group_by(QuotaAccount.quota_type).all()),
    }
