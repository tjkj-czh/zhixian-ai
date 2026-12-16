"""Authenticated task submission and polling for creation and revision."""
from hashlib import sha256

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context
from ...core.config import settings
from ...core.database import get_db
from ...domain.models import MusicProject, Task, uid, now
from ...gateways import vocal_music
from ...services import creation_queue as queue
from ...services.composition import revision_requests_vocals
from .projects import ComposeIn, RequestKey, ReviseIn, prepare_compose

router = APIRouter(prefix="/creation-tasks", tags=["创作任务"])


class CreationRequest(ComposeIn):
    vocal: bool = False


@router.get("/capabilities")
def capabilities(ctx: AuthContext = Depends(get_auth_context)):
    return {"vocal_song": vocal_music.available(), "instrumental_music": vocal_music.engine_available()}


def _owned(db, ctx):
    return db.query(Task).filter(Task.task_type.in_(queue.TYPES), Task.tenant_id == ctx.tenant_id,
                                 Task.user_id == ctx.user_id)


def _load(db, ctx, id, *, lock=False):
    query = _owned(db, ctx).filter(Task.id == id)
    job = (query.with_for_update() if lock else query).first()
    if not job:
        raise HTTPException(404, "创作任务不存在")
    return job


def _identity(ctx, request_key, data, kind, project_id=None):
    if not request_key:
        raise HTTPException(422, "缺少 Idempotency-Key")
    key = "async:" + sha256(f"{ctx.user_id}:{request_key}".encode()).hexdigest()
    excluded = {"vocal"} if isinstance(data, CreationRequest) and not data.vocal else None
    fingerprint = sha256(f"{kind}:{project_id}:{data.model_dump_json(exclude=excluded)}".encode()).hexdigest()
    return key, fingerprint


def _check_existing(job, fingerprint):
    if job.payload["fingerprint"] != fingerprint:
        raise HTTPException(409, "请求标识已用于其他任务")
    return queue.payload(job)


def _submit(db, ctx, kind, key, fingerprint, payload):
    db.scalar(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
              {"key": "creation-submit:" + ctx.user_id})
    existing = _owned(db, ctx).filter_by(idempotency_key=key).first()
    if existing:
        return _check_existing(existing, fingerprint)
    active = _owned(db, ctx).filter(Task.state.in_(queue.ACTIVE)).count()
    if active >= settings.CREATION_QUEUE_MAX_PER_USER:
        raise HTTPException(429, "创作队列已满，请等待已有任务完成")
    stamp = now()
    row = db.scalar(insert(Task).values(id=uid(), tenant_id=ctx.tenant_id, user_id=ctx.user_id,
        task_type=kind, state="QUEUED", progress=0, idempotency_key=key,
        payload={"fingerprint": fingerprint, **payload}, result={},
        events=[{"state": "QUEUED", "at": stamp.isoformat()}], created_at=stamp, updated_at=stamp,
    ).on_conflict_do_nothing(index_elements=["tenant_id", "idempotency_key"]).returning(Task.id))
    job = _owned(db, ctx).filter_by(idempotency_key=key).one()
    result = _check_existing(job, fingerprint)
    if row:
        db.commit()
    return result


@router.post("/compose", status_code=202)
def submit_compose(data: CreationRequest, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db), request_key: RequestKey = None):
    if not data.clues.strip():
        raise HTTPException(422, "请输入音乐创作提示词")
    key, fingerprint = _identity(ctx, request_key, data, "compose")
    existing = _owned(db, ctx).filter_by(idempotency_key=key).first()
    if existing:
        return _check_existing(existing, fingerprint)
    if data.vocal and data.instrumental:
        raise HTTPException(422, "请选择演唱版或器乐样带")
    if data.vocal and data.route == "local":
        raise HTTPException(422, "完整演唱歌词需要对话模型，请选择智能或专业创作")
    if data.vocal and not vocal_music.available():
        raise HTTPException(503, vocal_music.UNAVAILABLE)
    spec, profile, _ = prepare_compose(data, ctx, db)
    return _submit(db, ctx, "compose", key, fingerprint,
                   {"spec": {**spec, "vocal": data.vocal}, "voice_profile_id": profile.id if profile else None,
                    "profile_version": profile.profile_version if profile else None})


@router.post("/projects/{project_id}/revise", status_code=202)
def submit_revision(project_id: str, data: ReviseIn, ctx: AuthContext = Depends(get_auth_context),
                    db: Session = Depends(get_db), request_key: RequestKey = None):
    key, fingerprint = _identity(ctx, request_key, data, "revise", project_id)
    existing = _owned(db, ctx).filter_by(idempotency_key=key).first()
    if existing:
        return _check_existing(existing, fingerprint)
    project = db.query(MusicProject).filter_by(id=project_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
    if not project or not project.head_version_id:
        raise HTTPException(404, "作品版本不存在")
    base = data.base_version_id or project.head_version_id
    if base != project.head_version_id:
        raise HTTPException(409, "作品当前版本已变更，请打开最新版本")
    vocal = data.vocal or (data.sections is None and revision_requests_vocals(data.instruction))
    if vocal and not vocal_music.available():
        raise HTTPException(503, vocal_music.UNAVAILABLE)
    return _submit(db, ctx, "revise", key, fingerprint,
                   {"project_id": project.id, "base_version_id": base,
                    "instruction": data.instruction or "手动修改歌词",
                    "vocal": vocal,
                    "sections": [section.model_dump() for section in data.sections] if data.sections else None})


@router.get("")
def list_tasks(response: Response, limit: int = Query(20, ge=1, le=100),
               project_id: str | None = Query(None, max_length=32),
               ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    query = _owned(db, ctx)
    if project_id:
        query = query.filter(or_(Task.project_id == project_id, Task.payload["project_id"].as_string() == project_id))
    jobs = query.order_by(Task.created_at.desc(), Task.id.desc()).limit(limit).all()
    return {"tasks": [queue.payload(job, include_events=False) for job in jobs]}


@router.get("/{task_id}")
def get_task(task_id: str, response: Response, ctx: AuthContext = Depends(get_auth_context),
             db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    return queue.payload(_load(db, ctx, task_id))


@router.post("/{task_id}/cancel")
def cancel(task_id: str, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    job = _load(db, ctx, task_id, lock=True)
    if job.state in queue.ACTIVE:
        queue.record(job, "CANCELED", error="用户已取消任务")
        db.commit()
    elif job.state != "CANCELED":
        raise HTTPException(409, "任务已结束")
    return queue.payload(job)


@router.post("/{task_id}/retry")
def retry(task_id: str, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    db.scalar(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
              {"key": "creation-submit:" + ctx.user_id})
    job = _load(db, ctx, task_id, lock=True)
    if job.state not in ("FAILED", "CANCELED"):
        raise HTTPException(409, "只有失败或取消的任务可以重试")
    if _owned(db, ctx).filter(Task.state.in_(queue.ACTIVE)).count() >= settings.CREATION_QUEUE_MAX_PER_USER:
        raise HTTPException(429, "创作队列已满，请等待已有任务完成")
    queue.record(job, "QUEUED")
    db.commit()
    return queue.payload(job)
