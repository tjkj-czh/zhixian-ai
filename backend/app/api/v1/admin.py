"""管理后台 API v1：模型 / 任务 / 用户 / 配额 / 审计 / 系统概览。

全部接口走 `require_admin`：统一校验 Token、服务端会话、用户存在、is_active、role=admin。
停用用户会同时撤销其全部会话，实现“停用即时生效”。
"""
import csv
import shutil
import subprocess
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, require_admin, require_permission, write_audit
from ...core.config import settings
from ...core.database import get_db
from ...domain.models import (
    AuthSession, User, Task, ModelCapability, QuotaAccount, AuditLog, MusicProject,
    AgentSession, VoiceProfile, MusicAsset, now,
)
from ...gateways import llm_gateway
from ...gateways.llm_gateway import LLMError
from ...services.model_usage import track_usage
from ...services.creation_queue import payload as task_payload

router = APIRouter(prefix="/admin", tags=["管理后台"])
manage_models = require_permission("admin:model:toggle")


class ModelSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    provider: Literal["gateway", "custom"] = "gateway"
    capabilities: list[Literal["chat", "json"]] = Field(default_factory=lambda: ["chat", "json"], min_length=1, max_length=2)
    enabled: bool = False
    priority: int = Field(default=100, ge=0, le=1000)
    license_id: str | None = Field(default=None, max_length=40)

    @field_validator("capabilities")
    @classmethod
    def check_capabilities(cls, value):
        if "chat" not in value:
            raise ValueError("模型必须支持 chat")
        return list(dict.fromkeys(value))


class AddModel(ModelSettings):
    model_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")


class ModelProbe(BaseModel):
    model_id: str = Field(min_length=1, max_length=80)


class EnabledState(BaseModel):
    enabled: bool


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
            AuthSession.revoked_at.is_(None), AuthSession.expires_at > now()).scalar(),
        "task_by_state": dict(db.query(Task.state, func.count(Task.id)).group_by(Task.state).all()),
        "llm_status": llm_gateway.status(),
    }


@router.get("/models")
def list_models(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(ModelCapability).order_by(ModelCapability.priority, ModelCapability.model_id).all()
    return {"models": [_model_payload(m) for m in items], "llm_status": llm_gateway.status(),
            "gateway_configured": bool(settings.LLM_API_KEY)}


def _model_payload(m: ModelCapability) -> dict:
    return {
        "id": m.id, "model_id": m.model_id, "provider": m.provider,
        "capabilities": m.capabilities or [], "health": m.health,
        "enabled": m.enabled, "priority": m.priority,
        "license_id": m.license_id, "benchmark": m.benchmark or {},
    }


@router.post("/models", status_code=201, dependencies=[Depends(require_admin)])
def add_model(data: AddModel, ctx: AuthContext = Depends(manage_models), db: Session = Depends(get_db)):
    # Serialize registration by model ID, including on databases with legacy model records.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
               {"name": f"model-registry:{data.model_id}"})
    if db.query(ModelCapability.id).filter_by(model_id=data.model_id).first():
        raise HTTPException(409, "该模型 ID 已存在")
    model = ModelCapability(**data.model_dump())
    db.add(model)
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.model_add", target=data.model_id)
    db.commit()
    return _model_payload(model)


@router.put("/models/records/{record_id}", dependencies=[Depends(require_admin)])
def edit_model(record_id: str, data: ModelSettings,
               ctx: AuthContext = Depends(manage_models), db: Session = Depends(get_db)):
    model = db.get(ModelCapability, record_id, with_for_update=True)
    if model is None:
        raise HTTPException(404, "模型不存在")
    if model.provider != data.provider or model.capabilities != data.capabilities:
        model.health = "unknown"
    for key, value in data.model_dump().items():
        setattr(model, key, value)
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.model_edit", target=model.model_id,
                details={"enabled": model.enabled, "priority": model.priority})
    db.commit()
    return _model_payload(model)


@router.post("/models/probe", dependencies=[Depends(require_admin)])
def probe_model(data: ModelProbe,
                ctx: AuthContext = Depends(manage_models), db: Session = Depends(get_db)):
    model_id = data.model_id.strip()
    m = db.query(ModelCapability).filter_by(model_id=model_id).order_by(ModelCapability.created_at, ModelCapability.id).first()
    if not m and not any(p["model"] == model_id and not p.get("managed_id")
                         for p in llm_gateway.status()["providers"]):
        raise HTTPException(404, "模型不存在")
    try:
        with track_usage(ctx.tenant_id, ctx.user_id, "probe"):
            llm_gateway.chat([{"role": "user", "content": "ping"}], max_tokens=8, timeout=6,
                             retries=0, model=model_id, probe=True)
        health = "healthy"
    except LLMError as error:
        health = {"unavailable": "unavailable", "circuit_open": "circuit_open"}.get(error.code, "unhealthy")
    if m:
        m.health = health
    db.commit()
    return {"model_id": model_id, "health": health}


@router.post("/models/{model_id:path}/toggle", dependencies=[Depends(require_admin)])
def toggle_model(model_id: str, data: EnabledState | None = None,
                 ctx: AuthContext = Depends(manage_models),
                 db: Session = Depends(get_db)):
    m = db.query(ModelCapability).filter_by(model_id=model_id).order_by(ModelCapability.created_at, ModelCapability.id).with_for_update().first()
    if not m:
        raise HTTPException(404, "模型不存在")
    m.enabled = data.enabled if data is not None else not m.enabled
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="admin.model_toggle", target=model_id, details={"enabled": m.enabled})
    db.commit()
    return {"model_id": model_id, "enabled": m.enabled}


@router.get("/tasks")
def list_tasks(state: str | None = None, limit: int = 50,
               ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Task)
    if state:
        q = q.filter_by(state=state)
    items = q.order_by(Task.created_at.desc(), Task.id.desc()).limit(max(1, min(limit, 200))).all()
    return {"tasks": [task_payload(task, include_events=False) for task in items]}


@router.get("/users")
def list_users(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    items = db.query(User).order_by(User.created_at.desc()).all()
    return {"users": [{
        "id": u.id, "username": u.username, "display_name": u.display_name,
        "email": u.email, "role": u.role, "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    } for u in items]}


@router.post("/users/{target_id}/toggle")
def toggle_user(target_id: str, data: EnabledState | None = None,
                ctx: AuthContext = Depends(require_admin),
                db: Session = Depends(get_db)):
    if target_id == ctx.user_id:
        raise HTTPException(400, "不能停用当前登录的管理员账号")
    u = db.get(User, target_id, with_for_update=True)
    if not u:
        raise HTTPException(404, "用户不存在")
    u.is_active = data.enabled if data is not None else not u.is_active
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
    by_type = dict(db.query(QuotaAccount.quota_type, func.sum(QuotaAccount.used))
                   .group_by(QuotaAccount.quota_type).all())
    return {
        "total_tokens_used": by_type.get("tokens") or 0,
        "note": "计费基于实际可核对用量；无真实供应商账单时仅展示账本使用量，不虚构金额",
        "by_type": by_type,
    }


@router.get("/agents")
def agents(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    count, last = db.query(func.count(AgentSession.id), func.max(AgentSession.updated_at)).one()
    providers = llm_gateway.status()["providers"]
    return {"sessions": count, "last_activity": last.isoformat() if last else None,
            "external_model_available": any(p["enabled"] and not p["circuit_open"]
                                            and {"chat", "json"} <= set(p["capabilities"]) for p in providers)}


@router.get("/rights")
def rights(ctx: AuthContext = Depends(require_admin), db: Session = Depends(get_db)):
    scopes = ("analyze", "synthesize", "train")
    counts = db.query(*(func.count().filter(
        func.json_typeof(VoiceProfile.consent_scope[scope]) == "boolean",
        VoiceProfile.consent_scope[scope].as_string() == "true",
    ) for scope in scopes)).one()
    licenses = db.query(ModelCapability.model_id, ModelCapability.license_id).order_by(ModelCapability.model_id)
    return {"voice_consents": dict(zip(scopes, counts)),
            "model_licenses": [{"model_id": key, "license_id": value} for key, value in licenses]}


@router.get("/gpu")
def gpu(ctx: AuthContext = Depends(require_admin)):
    devices = []
    status = "unavailable"
    executable = shutil.which("nvidia-smi")
    if executable:
        try:
            output = subprocess.run(
                [executable, "--query-gpu=index,name,memory.used,memory.total,utilization.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
                timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for row in csv.reader(output.stdout.splitlines(), skipinitialspace=True):
                if len(row) == 5:
                    index, name, used, total, load = row
                    devices.append({"index": index, "name": name, "used_mib": used,
                                    "total_mib": total, "utilization_pct": load})
            status = "ok" if devices else "no_devices"
        except subprocess.CalledProcessError as error:
            diagnostic = (error.stdout or "") + (error.stderr or "")
            if "No devices were found" in diagnostic:
                status = "no_devices"
        except (OSError, subprocess.TimeoutExpired):
            status = "unavailable"
    return {"status": status, "devices": devices}


@router.get("/system")
def system(ctx: AuthContext = Depends(require_admin)):
    return {"environment": settings.ENV, "version": settings.APP_VERSION,
            "storage_backend": settings.STORAGE_BACKEND, "redis_configured": bool(settings.REDIS_URL),
            "gateway_configured": bool(settings.LLM_API_KEY),
            "creation_queue_per_user": settings.CREATION_QUEUE_MAX_PER_USER,
            "voice_concurrency": settings.AUDIO_ANALYSIS_GLOBAL_CONCURRENCY}
