"""声音 API v1：上传分析 / 音域测试 / 画像 / 推荐 / 清理核查。

安全边界：
- 身份只来自服务端会话（AuthContext），所有查询同时按 tenant_id + user_id 过滤；
- 上传分块读取并在应用层限制大小，WAV 解析与分析在线程池执行、带并发闸门和超时；
- 画像数量上限对上传与音域测试两条路径统一生效，并用用户行锁防止并发绕过；
- 数据库提交失败补偿删除文件；删除失败落库为待处理任务，可重试核查。
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context, require_admin
from ...core.config import settings
from ...core.database import get_db
from ...domain.models import StorageCleanupTask, User, VoiceProfile, VoiceSample, uid
from ...gateways import storage
from ...schemas.voice import RangeTestIn
from ...services import pitch, recommend
from ...services.analysis_pool import AnalysisBusy, AnalysisTimeout, run_analysis

router = APIRouter(prefix="/voice", tags=["声音"])
log = logging.getLogger("zhixian.voice")

MAX_PROFILES = settings.VOICE_MAX_PROFILES
MAX_BYTES = settings.AUDIO_MAX_UPLOAD_MB * 1024 * 1024
CHUNK = max(64 * 1024, settings.AUDIO_UPLOAD_CHUNK_BYTES)
AUDIO_LIMITS = pitch.AudioLimits(
    min_seconds=settings.AUDIO_MIN_SECONDS,
    max_seconds=settings.AUDIO_MAX_SECONDS,
    max_decoded_samples=settings.AUDIO_MAX_DECODED_SAMPLES,
    max_bytes=MAX_BYTES,
)
CONSENT_DEFAULT = {"analyze": True, "synthesize": False, "train": False}


# --------------------------------------------------------------------------- 内部工具


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _client_filename(raw: str | None) -> str:
    name = (raw or "voice.wav").replace("\\", "/").split("/")[-1]
    return "".join(ch for ch in name if ch.isprintable())[:200] or "voice.wav"


def _queue_cleanup(db: Session, key: str, reason: str, ctx: AuthContext,
                   error: Exception | None = None) -> None:
    """文件删除失败必须留痕，不允许静默吞掉。"""
    db.add(StorageCleanupTask(
        id=uid(), tenant_id=ctx.tenant_id, user_id=ctx.user_id, storage_key=key,
        reason=reason[:60], status="pending", attempts=0,
        last_error=(str(error)[:500] if error else None),
    ))
    db.commit()


def _safe_delete(db: Session, key: str, reason: str, ctx: AuthContext) -> bool:
    try:
        storage.delete(key)
        return True
    except Exception as exc:  # noqa: BLE001 - 需要记录任意存储异常
        log.warning("voice file delete failed key=%s err=%s", key, exc)
        try:
            _queue_cleanup(db, key, reason, ctx, exc)
        except Exception:  # noqa: BLE001
            log.exception("failed to enqueue cleanup task key=%s", key)
        return False


def _limit_error() -> HTTPException:
    return HTTPException(400, f"声音画像已达 {MAX_PROFILES} 份上限，请先删除旧画像")


def _lock_user(db: Session, ctx: AuthContext) -> None:
    """串行化同一用户的"查数量 + 插入"，防止并发绕过上限（PostgreSQL 生效）。"""
    db.query(User.id).filter(User.id == ctx.user_id).with_for_update().first()


async def _read_limited(audio: UploadFile, request) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        if await request.is_disconnected():
            raise HTTPException(499, "客户端已取消上传")
        chunk = await audio.read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_BYTES:
            raise HTTPException(413, f"文件过大（上限 {settings.AUDIO_MAX_UPLOAD_MB}MB），建议截取 30–60 秒片段")
        chunks.append(chunk)
    return b"".join(chunks)


def _payload(p: VoiceProfile) -> dict:
    return {
        "id": p.id, "name": p.name, "source": p.source,
        "measurement_source": p.measurement_source,
        "profile_version": p.profile_version,
        "algorithm_version": p.algorithm_version,
        "min_midi": p.min_midi, "max_midi": p.max_midi,
        "comfort_min_midi": p.comfort_min_midi, "comfort_max_midi": p.comfort_max_midi,
        "voice_type": p.voice_type, "confidence": p.confidence,
        "features": p.features or {}, "data_quality": p.data_quality or {},
        "consent_scope": p.consent_scope or {},
        "measured_at": p.measured_at.isoformat() if p.measured_at else None,
        "assessed_at": (p.assessed_at.isoformat() if p.assessed_at else None)
        or (p.features or {}).get("assessed_at")
        or (p.created_at.isoformat() if p.created_at else None),
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _create_profile(db: Session, ctx: AuthContext, *, name: str, legacy_source: str,
                    features: dict) -> VoiceProfile:
    comfort = features.get("comfortable_range") or {}
    profile = VoiceProfile(
        id=uid(), tenant_id=ctx.tenant_id, user_id=ctx.user_id, name=name[:120],
        profile_version="2.0", source=legacy_source,
        measurement_source=features.get("measurement_source"),
        algorithm_version=features.get("algorithm_version"),
        min_midi=features["min_midi"], max_midi=features["max_midi"],
        comfort_min_midi=comfort.get("min_midi"), comfort_max_midi=comfort.get("max_midi"),
        voice_type=features.get("register_descriptor"),
        confidence=features.get("confidence"),
        features=features, data_quality=features.get("audio_quality") or {},
        consent_scope=dict(CONSENT_DEFAULT),
        measured_at=_now() if features.get("measurement_source") != "manual_assessment" else None,
        assessed_at=_now(),
    )
    db.add(profile)
    return profile


# --------------------------------------------------------------------------- 配置


@router.get("/config")
def voice_config():
    """前后端共用的音频标准与阈值，避免两边口径漂移。"""
    return {
        "max_upload_mb": settings.AUDIO_MAX_UPLOAD_MB,
        "min_seconds": settings.AUDIO_MIN_SECONDS,
        "max_seconds": settings.AUDIO_MAX_SECONDS,
        "max_profiles": MAX_PROFILES,
        "sample_rate_hz": 22050,
        "thresholds": {
            "min_confidence": settings.RANGE_MIN_CONFIDENCE,
            "min_duration_seconds": settings.RANGE_MIN_DURATION,
            "deviation_tolerance_cents": settings.RANGE_DEVIATION_TOLERANCE_CENTS,
            "max_deviation_cents": settings.RANGE_MAX_DEVIATION_CENTS,
        },
        "engines": {
            "server_default": "yin",
            "available": list(pitch.ENGINES),
            "client": "audio-worklet-yin-1.0.0",
        },
    }


# --------------------------------------------------------------------------- 上传


@router.post("/upload")
async def upload_voice(
    request: Request,
    audio: UploadFile = File(...),
    name: str = Form("我的声色"),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    filename = _client_filename(audio.filename)
    if not filename.lower().endswith((".wav", ".wave")):
        raise HTTPException(400, "目前支持 WAV 格式")

    data = await _read_limited(audio, request)
    if not data:
        raise HTTPException(400, "上传内容为空，请选择有效的 WAV 文件")

    try:
        features = await run_analysis(
            pitch.analyze_bytes, data, limits=AUDIO_LIMITS,
            measurement_source="uploaded_audio",
        )
    except pitch.AudioRejected as exc:
        raise HTTPException(400, exc.message)
    except AnalysisBusy as exc:
        raise HTTPException(503, str(exc))
    except AnalysisTimeout as exc:
        raise HTTPException(504, str(exc))
    except Exception:  # noqa: BLE001
        log.exception("voice analysis failed")
        raise HTTPException(400, "音频无法解析，请确认是未损坏的 WAV 文件")

    sha = hashlib.sha256(data).hexdigest()
    since = _now() - timedelta(seconds=settings.UPLOAD_DEDUP_WINDOW_SECONDS)
    dup = db.query(VoiceSample.id).filter(
        VoiceSample.user_id == ctx.user_id,
        VoiceSample.tenant_id == ctx.tenant_id,
        VoiceSample.sha256 == sha,
        VoiceSample.created_at >= since,
    ).first()
    if dup:
        raise HTTPException(409, "该音频刚刚已提交过，请勿重复上传")

    try:
        _lock_user(db, ctx)
        total = db.query(VoiceProfile).filter_by(
            tenant_id=ctx.tenant_id, user_id=ctx.user_id).count()
        if total >= MAX_PROFILES:
            raise _limit_error()
    except HTTPException:
        db.rollback()
        raise

    storage_key = None
    try:
        storage_key = storage.save(data, "voice-samples", ".wav")
        profile = _create_profile(db, ctx, name=name or "我的声色",
                                  legacy_source="upload", features=features)
        db.flush()
        db.add(VoiceSample(
            id=uid(), tenant_id=ctx.tenant_id, user_id=ctx.user_id,
            profile_id=profile.id, filename=filename,
            storage_key=storage_key, sha256=sha,
            duration=features.get("duration"),
            quality_flags=features.get("audio_quality") or {},
        ))
        db.commit()
    except HTTPException:
        db.rollback()
        if storage_key:
            _safe_delete(db, storage_key, "upload_rollback", ctx)
        raise
    except Exception:  # noqa: BLE001
        db.rollback()
        log.exception("voice profile persist failed")
        if storage_key:
            _safe_delete(db, storage_key, "upload_rollback", ctx)
        raise HTTPException(500, "声音档案保存失败，请稍后重试")

    return {"profile": _payload(profile)}


# --------------------------------------------------------------------------- 音域测试


def _parse_range_payload(data: dict) -> RangeTestIn:
    try:
        return RangeTestIn.model_validate(data)
    except ValidationError as exc:
        errors = exc.errors()
        msg = errors[0].get("msg", "参数不合法") if errors else "参数不合法"
        msg = msg.replace("Value error, ", "")
        raise HTTPException(400, msg)


@router.post("/range-test")
async def range_test(
    data: dict = Body(...),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    payload = _parse_range_payload(data)

    try:
        if payload.mode == "manual_assessment":
            features = pitch.analyze_manual(payload.notes or [])
            legacy_source = "test"
        else:
            features = await run_analysis(
                pitch.analyze_live_test, payload.hits or [], payload.engine_version,
                {
                    "min_confidence": settings.RANGE_MIN_CONFIDENCE,
                    "min_duration": settings.RANGE_MIN_DURATION,
                    "deviation_tolerance_cents": settings.RANGE_DEVIATION_TOLERANCE_CENTS,
                    "max_deviation_cents": settings.RANGE_MAX_DEVIATION_CENTS,
                },
            )
            legacy_source = "test"
    except pitch.AudioRejected as exc:
        raise HTTPException(400, exc.message)
    except AnalysisBusy as exc:
        raise HTTPException(503, str(exc))
    except AnalysisTimeout as exc:
        raise HTTPException(504, str(exc))

    try:
        _lock_user(db, ctx)
        total = db.query(VoiceProfile).filter_by(
            tenant_id=ctx.tenant_id, user_id=ctx.user_id).count()
        if total >= MAX_PROFILES:
            raise _limit_error()
        profile = _create_profile(db, ctx, name=payload.name,
                                  legacy_source=legacy_source, features=features)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:  # noqa: BLE001
        db.rollback()
        log.exception("range test persist failed")
        raise HTTPException(500, "声音画像保存失败，请稍后重试")

    return {"profile": _payload(profile)}


# --------------------------------------------------------------------------- 画像


@router.get("/profiles")
def list_profiles(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    items = db.query(VoiceProfile).filter_by(
        tenant_id=ctx.tenant_id, user_id=ctx.user_id
    ).order_by(VoiceProfile.created_at.desc()).all()
    return {"profiles": [_payload(p) for p in items], "limit": MAX_PROFILES}


@router.get("/profiles/{profile_id}")
def get_profile(profile_id: str, ctx: AuthContext = Depends(get_auth_context),
                db: Session = Depends(get_db)):
    p = db.query(VoiceProfile).filter_by(
        id=profile_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
    if not p:
        raise HTTPException(404, "画像不存在")
    return {"profile": _payload(p)}


@router.delete("/profiles/{profile_id}")
def delete_profile(profile_id: str, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    p = db.query(VoiceProfile).filter_by(
        id=profile_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
    if not p:
        raise HTTPException(404, "画像不存在")
    samples = db.query(VoiceSample).filter_by(
        profile_id=profile_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).all()
    keys = [s.storage_key for s in samples if s.storage_key]
    # 先落地子表删除再删主表：PostgreSQL 的 FK 约束不会等待 SQLAlchemy 的排序
    db.query(VoiceSample).filter_by(
        profile_id=profile_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id
    ).delete(synchronize_session=False)
    db.flush()
    db.delete(p)
    db.commit()

    pending = 0
    for key in keys:
        if not _safe_delete(db, key, "delete_profile", ctx):
            pending += 1
    return {"deleted": profile_id, "files": {"total": len(keys), "pending_cleanup": pending}}


@router.get("/profiles/{profile_id}/recommend")
def get_recommend(profile_id: str, topic: str = "其他",
                  ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    p = db.query(VoiceProfile).filter_by(
        id=profile_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
    if not p:
        raise HTTPException(404, "画像不存在")
    try:
        return recommend(p.features or {}, topic[:40],
                         profile_meta={"id": p.id, "profile_version": p.profile_version})
    except ValueError as exc:
        raise HTTPException(400, str(exc))


# --------------------------------------------------------------------------- 清理任务（管理员）


@router.get("/maintenance/cleanup")
def list_cleanup_tasks(status: str = "pending", limit: int = 50,
                       ctx: AuthContext = Depends(require_admin),
                       db: Session = Depends(get_db)):
    limit = max(1, min(200, limit))
    q = db.query(StorageCleanupTask).filter(StorageCleanupTask.tenant_id == ctx.tenant_id)
    if status in ("pending", "done", "failed"):
        q = q.filter(StorageCleanupTask.status == status)
    items = q.order_by(StorageCleanupTask.created_at.asc()).limit(limit).all()
    return {"tasks": [{
        "id": t.id, "storage_key": t.storage_key, "reason": t.reason,
        "status": t.status, "attempts": t.attempts, "last_error": t.last_error,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    } for t in items]}


@router.post("/maintenance/cleanup/retry")
def retry_cleanup_tasks(limit: int = 50, ctx: AuthContext = Depends(require_admin),
                        db: Session = Depends(get_db)):
    limit = max(1, min(200, limit))
    tasks = db.query(StorageCleanupTask).filter(
        StorageCleanupTask.tenant_id == ctx.tenant_id,
        StorageCleanupTask.status.in_(("pending", "failed")),
    ).order_by(StorageCleanupTask.created_at.asc()).limit(limit).all()

    done = failed = 0
    for t in tasks:
        t.attempts += 1
        try:
            storage.delete(t.storage_key)
            t.status = "done"
            t.last_error = None
            done += 1
        except Exception as exc:  # noqa: BLE001 - 核查结果必须落库
            t.status = "failed"
            t.last_error = str(exc)[:500]
            failed += 1
        db.commit()
    return {"retried": len(tasks), "done": done, "failed": failed}
