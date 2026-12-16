"""项目/创作 API v1：作品库 / 生成 / 修改 / 版本 / 任务。"""
from hashlib import sha256
import re
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import and_, func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context
from ...core.database import get_db
from ...domain.models import AgentSession, Task, VoiceProfile, MusicProject, MusicVersion, MusicAsset, uid
from ...gateways import vocal_music
from ...gateways import storage
from ...services import compose, revise, activate_version
from ...services.composition import revision_requests_vocals, saved_result
from ...services.model_usage import track_usage
from ...services import project_covers
from ...services.storage_cleanup import enqueue

router = APIRouter(prefix="/projects", tags=["创作"])
compose_slots = BoundedSemaphore(2)

_INSTRUMENT_LABELS = {
    "nylon": "尼龙吉他", "steel": "钢弦吉他", "clean_guitar": "清音电吉他",
    "overdrive": "失真电吉他", "piano": "钢琴", "rhodes": "电钢琴",
    "strings": "弦乐", "upright bass": "低音提琴", "synth bass": "合成贝斯",
    "bass": "贝斯", "synth_bass": "合成贝斯", "percussion": "打击乐", "drums": "鼓组",
    "zither": "古筝", "flute": "笛子", "sax": "萨克斯", "saxophone": "萨克斯",
    "horn": "圆号", "trumpet": "小号", "tuba": "大号", "organ": "管风琴",
    "pad": "合成铺底", "accordion": "手风琴", "vibes": "颤音琴", "synth": "合成器",
}


def _version_instruments(version: MusicVersion) -> list[str]:
    manifest = version.manifest or {}
    tracks = ((manifest.get("score") or {}).get("tracks") or [])
    if tracks:
        return [f"{track.get('name', '音轨')}（{_INSTRUMENT_LABELS.get(track.get('instrument'), track.get('instrument'))}）"
                for track in tracks if track.get("instrument")]

    arrangement_data = manifest.get("arrangement") or {}
    plan = arrangement_data.get("plan") or {}
    synth = manifest.get("synth") or {}
    generation = synth.get("generation") or {}
    params = generation.get("request_parameters") or {}
    direction = str(plan.get("vocal_caption") or params.get("prompt") or "").lower()
    instruments: list[str] = []

    lead = plan.get("lead")
    if lead in _INSTRUMENT_LABELS:
        instruments.append(_INSTRUMENT_LABELS[lead])

    aliases = {
        "钢弦吉他": ("steel-string guitar", "steel string guitar"), "尼龙吉他": ("nylon guitar",),
        "电吉他": ("electric guitar",), "吉他": ("guitar",),
        "钢琴": ("piano",), "电钢琴": ("rhodes", "electric piano"),
        "弦乐": ("strings", "string section"), "贝斯": ("bass",),
        "低音提琴": ("upright bass", "double bass"), "打击乐": ("percussion",),
        "刷子鼓": ("brush percussion", "brushed percussion", "brushed drums"), "鼓组": ("drums",),
        "古筝": ("zither", "guzheng"), "笛子": ("flute",), "萨克斯": ("sax", "saxophone"),
        "圆号": ("horn", "horns"), "小号": ("trumpet",), "大号": ("tuba",),
        "管风琴": ("organ",), "手风琴": ("accordion",), "颤音琴": ("vibes", "vibraphone"),
        "合成器": ("synth", "synthesizer", "synths"),
    }
    for label, phrases in aliases.items():
        if label not in instruments and any(
            re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", direction)
            for phrase in phrases
        ):
            instruments.append(label)
    if any(label in instruments for label in ("钢弦吉他", "尼龙吉他", "电吉他")):
        instruments = [label for label in instruments if label != "吉他"]
    for specific, generic in (("电钢琴", "钢琴"), ("低音提琴", "贝斯"), ("刷子鼓", "打击乐"), ("刷子鼓", "鼓组")):
        if specific in instruments and generic in instruments:
            instruments.remove(generic)
    return instruments


class ComposeIn(BaseModel):
    topic: str = Field(default="风景", max_length=40)
    clues: str = Field(default="", max_length=500)
    style: str = Field(default="", max_length=64)
    mood: str = Field(default="", max_length=64)
    instrumental: bool = False
    use_latest_profile: bool = False
    bpm: int | None = Field(default=None, ge=40, le=200)
    key: str | None = Field(default=None, max_length=4)
    mode: str | None = Field(default=None, pattern="^(major|minor)$")
    route: str = Field(default="fast", pattern="^(fast|professional|local)$")
    constraint_level: str = Field(default="best_effort", pattern="^(best_effort|hard)$")
    voice_profile_id: str | None = None
    # 推荐 → 创作的交接字段：前端必须原样回传，服务端据此校验画像版本与音域
    profile_version: str | None = None
    min_midi: float | None = Field(default=None, ge=24, le=108)
    max_midi: float | None = Field(default=None, ge=24, le=108)
    comfortable_range: dict | None = None


class ReviseIn(BaseModel):
    instruction: str = Field(default="", max_length=500)
    base_version_id: str | None = Field(default=None, max_length=32)
    vocal: bool = False
    sections: list["EditedSection"] | None = Field(default=None, min_length=1, max_length=12)

    @model_validator(mode="after")
    def require_revision(self):
        self.instruction = self.instruction.strip()
        if not self.instruction and self.sections is None:
            raise ValueError("请输入修改要求或歌词")
        return self


class EditedSection(BaseModel):
    type: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    lines: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]] = Field(
        min_length=1, max_length=12)


RequestKey = Annotated[str | None, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_-]{1,64}$")]


def prepare_compose(data: ComposeIn, ctx: AuthContext, db: Session):
    profile = None
    if data.instrumental and not data.clues.strip():
        raise HTTPException(422, "请输入音乐创作提示词")
    if data.voice_profile_id:
        profile = db.query(VoiceProfile).filter_by(
            id=data.voice_profile_id, user_id=ctx.user_id, tenant_id=ctx.tenant_id).first()
        if not profile:
            raise HTTPException(404, "声音画像不存在")
        if data.profile_version and data.profile_version != profile.profile_version:
            raise HTTPException(409, "声音画像已更新，请重新获取推荐参数")
        if data.min_midi is not None and data.max_midi is not None:
            if abs(data.min_midi - profile.min_midi) > 0.5 or abs(data.max_midi - profile.max_midi) > 0.5:
                raise HTTPException(409, "交接音域与当前画像不一致，请重新获取推荐参数")
    elif data.use_latest_profile:
        profile = (db.query(VoiceProfile).filter_by(user_id=ctx.user_id, tenant_id=ctx.tenant_id)
                   .order_by(VoiceProfile.created_at.desc(), VoiceProfile.id.desc()).first())

    if data.instrumental and data.route != "local" and not vocal_music.engine_available():
        raise HTTPException(503, vocal_music.MUSIC_UNAVAILABLE)

    style = data.style
    bpm = data.bpm
    if not data.clues.strip() and not data.instrumental and profile and (not style or not bpm):
        from ...services import recommend
        features = {**(profile.features or {}), "min_midi": profile.min_midi, "max_midi": profile.max_midi}
        rec = recommend(features, data.topic)
        top = rec["recommendations"][0] if rec["recommendations"] else {"style": "抒情流行", "bpm": 88}
        style = style or top["style"]
        bpm = bpm or top["bpm"]

    spec_data = {
        "project_id": uid(), "topic": data.topic, "genre": style, "clues": data.clues, "mood": data.mood,
        "route": data.route, "constraint_level": data.constraint_level, "instrumental": data.instrumental,
    }
    if bpm:
        spec_data["tempo"] = bpm
    if data.key:
        spec_data["key"] = data.key
    if data.mode:
        spec_data["mode"] = data.mode
    handoff = {
        "voice_profile_id": profile.id if profile else None,
        "profile_version": profile.profile_version if profile else None,
        "topic": data.topic,
        "style": style,
        "min_midi": profile.min_midi if profile else None,
        "max_midi": profile.max_midi if profile else None,
        "comfortable_range": data.comfortable_range,
        "measurement_source": profile.measurement_source if profile else None,
    }
    return spec_data, profile, handoff


def compose_response(result, clues, handoff):
    result["clues"] = clues
    result["handoff"] = {**handoff, "style": handoff["style"] or result["spec"]["genre"],
                         "bpm": result["spec"]["tempo"], "key": result["spec"]["key"],
                         "mode": result["spec"]["mode"]}
    return result


@router.post("/compose")
def create_composition(data: ComposeIn, ctx: AuthContext = Depends(get_auth_context),
                       db: Session = Depends(get_db), request_key: RequestKey = None):
    key = "sync:" + sha256(f"{ctx.user_id}:{request_key}".encode()).hexdigest() if request_key else None
    fingerprint = sha256(data.model_dump_json().encode()).hexdigest()
    if key:
        locked = db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": key})
        if not locked:
            raise HTTPException(409, "该创作请求正在处理，请稍后重试")
        record = db.query(Task).filter_by(tenant_id=ctx.tenant_id, user_id=ctx.user_id, idempotency_key=key).first()
        if record:
            if record.payload["fingerprint"] != fingerprint:
                raise HTTPException(409, "请求标识已用于其他创作")
            project = db.get(MusicProject, record.project_id) if record.project_id else None
            version = db.get(MusicVersion, record.result["version_id"])
            if not project or not version:
                raise HTTPException(410, "该请求的作品已删除")
            return compose_response(saved_result(project, version), data.clues, record.result["handoff"])

    spec_data, profile, handoff = prepare_compose(data, ctx, db)
    if not compose_slots.acquire(blocking=False):
        raise HTTPException(503, "音乐渲染正在处理其他请求，请稍后重试")

    def finish(project, version):
        db.add(Task(tenant_id=ctx.tenant_id, user_id=ctx.user_id, project_id=project.id,
                    task_type="compose_sync", state="SUCCEEDED", progress=100, idempotency_key=key,
                    payload={"fingerprint": fingerprint}, result={"version_id": version.id, "handoff": handoff}))

    try:
        with track_usage(ctx.tenant_id, ctx.user_id, "compose"):
            result = compose(db, ctx.user_id, ctx.tenant_id, spec_data, profile, finish=finish if key else None)
        return compose_response(result, data.clues, handoff)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except (OSError, SQLAlchemyError) as exc:
        raise HTTPException(500, "无法保存作品，请稍后重试") from exc
    finally:
        compose_slots.release()


@router.get("")
def list_projects(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    latest_covers = db.query(
        Task.project_id.label("project_id"), Task.state.label("state"), Task.error.label("error"),
        Task.payload["version_id"].as_string().label("version_id"),
        func.row_number().over(partition_by=Task.project_id,
                               order_by=(Task.created_at.desc(), Task.id.desc())).label("position"),
    ).filter(Task.task_type == "cover", Task.tenant_id == ctx.tenant_id,
             Task.user_id == ctx.user_id).subquery()
    items = (db.query(MusicProject, MusicVersion.manifest["midi_key"].as_string(), MusicVersion.version_no,
                      MusicAsset.id, latest_covers.c.state, latest_covers.c.error)
             .outerjoin(MusicVersion, MusicVersion.id == MusicProject.head_version_id)
             .outerjoin(MusicAsset, (MusicAsset.project_id == MusicProject.id) &
                        (MusicAsset.tenant_id == MusicProject.tenant_id) & (MusicAsset.kind == "cover"))
             .outerjoin(latest_covers, and_(latest_covers.c.project_id == MusicProject.id,
                        latest_covers.c.version_id == MusicProject.head_version_id,
                        latest_covers.c.position == 1))
             .filter(MusicProject.tenant_id == ctx.tenant_id, MusicProject.user_id == ctx.user_id)
             .order_by(MusicProject.updated_at.desc()).all())
    return {"projects": [{**_payload(p), "has_midi": bool(midi_key), "version_no": number,
                          "has_cover": bool(cover_id), "cover_state": cover_state,
                          "cover_error": cover_error}
                          for p, midi_key, number, cover_id, cover_state, cover_error in items]}


@router.get("/{project_id}")
def get_project(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                db: Session = Depends(get_db)):
    p = _owned_project(db, ctx, project_id)
    versions = db.query(MusicVersion).filter_by(project_id=project_id).order_by(MusicVersion.version_no).all()
    data = _payload(p)
    data.update(_cover_status(db, p))
    data["versions"] = [{
        "id": v.id, "version_no": v.version_no, "parent_ids": v.parent_ids,
        "change_note": v.change_note, "qc_status": v.qc_status,
        "is_current": v.id == p.head_version_id,
        "instruments": _version_instruments(v),
        "created_at": v.created_at.isoformat() if v.created_at else None,
    } for v in versions]
    head = next((v for v in versions if v.id == p.head_version_id), None)
    if head:
        data["version_no"] = head.version_no
        data["lyrics"] = head.manifest.get("lyrics")
        data["score"] = head.manifest.get("score")
        data["spec"] = head.manifest.get("spec")
        data["arrangement"] = head.manifest.get("arrangement")
        data["synth"] = head.manifest.get("synth")
        data["instruments"] = _version_instruments(head)
        data["midi_url"] = f"/api/v1/projects/{p.id}/midi" if head.manifest.get("midi_key") else None
    return {"project": data}


@router.post("/{project_id}/revise")
def revise_project(project_id: str, data: ReviseIn,
                   ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    version = (db.query(MusicVersion).join(MusicProject, MusicProject.head_version_id == MusicVersion.id)
               .filter(MusicProject.id == project_id, MusicProject.user_id == ctx.user_id,
                       MusicProject.tenant_id == ctx.tenant_id).first())
    if (data.vocal or (data.sections is None and revision_requests_vocals(data.instruction))
            or (version and (version.manifest.get("synth") or {}).get("audio_kind") == "vocal_mix")):
        raise HTTPException(409, "演唱版改稿请通过异步创作任务提交")
    if not compose_slots.acquire(blocking=False):
        raise HTTPException(503, "音乐渲染正在处理其他请求，请稍后重试")
    try:
        with track_usage(ctx.tenant_id, ctx.user_id, "revise"):
            return revise(db, ctx.user_id, ctx.tenant_id, project_id, data.instruction or "手动修改歌词",
                          sections=[section.model_dump() for section in data.sections] if data.sections else None,
                          base_version_id=data.base_version_id)
    except ValueError as exc:
        if str(exc) == "VERSION_CHANGED":
            raise HTTPException(409, "作品当前版本已变更，请打开最新版本") from exc
        raise HTTPException(404, str(exc))
    finally:
        compose_slots.release()


@router.get("/{project_id}/audio")
def project_audio(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                  db: Session = Depends(get_db), version_id: str | None = Query(None, max_length=32)):
    return _project_file(project_id, ctx, db, "audio", "audio/wav", ".wav", version_id)


@router.get("/{project_id}/midi")
def project_midi(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                 db: Session = Depends(get_db), version_id: str | None = Query(None, max_length=32)):
    return _project_file(project_id, ctx, db, "midi", "audio/midi", ".mid", version_id)


def _owned_project(db, ctx, project_id, *, lock=False):
    query = db.query(MusicProject).filter_by(id=project_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id)
    project = (query.with_for_update() if lock else query).first()
    if not project:
        raise HTTPException(404, "作品不存在")
    return project


def _cover_status(db, project):
    if project_covers.artwork_asset(db, project):
        return {"has_cover": True, "cover_state": "SUCCEEDED", "cover_error": None}
    job = project_covers.latest_task(db, project)
    return {"has_cover": False, "cover_state": job.state if job else None,
            "cover_error": job.error if job else None}


@router.get("/{project_id}/cover")
def project_cover(project_id: str, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    asset = project_covers.artwork_asset(db, _owned_project(db, ctx, project_id))
    path = storage.path(asset.storage_key) if asset else None
    if not path or not path.is_file():
        raise HTTPException(404, "封面不存在")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "private, no-store"})


@router.get("/{project_id}/cover/status")
def project_cover_status(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                         db: Session = Depends(get_db)):
    return _cover_status(db, _owned_project(db, ctx, project_id))


@router.post("/{project_id}/cover", status_code=202)
def generate_project_cover(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                           db: Session = Depends(get_db)):
    project = _owned_project(db, ctx, project_id, lock=True)
    status = _cover_status(db, project)
    if status["has_cover"] or status["cover_state"] in ("QUEUED", "RUNNING"):
        return status
    version = db.get(MusicVersion, project.head_version_id) if project.head_version_id else None
    if not version or version.project_id != project.id:
        raise HTTPException(409, "作品尚无可用版本")
    if not project_covers.image_provider(db):
        raise HTTPException(503, "请先在模型供应商中启动一个图像生成模型")
    brief = (version.manifest or {}).get("cover_brief") or project_covers.original_brief(db, project)
    project_covers.enqueue_cover(db, project, version, brief)
    db.commit()
    return {"has_cover": False, "cover_state": "QUEUED", "cover_error": None}


def _project_file(project_id, ctx, db, kind, media_type, extension, version_id):
    project = db.query(MusicProject).filter_by(
        id=project_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
    if not project:
        raise HTTPException(404, "作品不存在")
    target = version_id or project.head_version_id
    version = db.get(MusicVersion, target) if target else None
    if not version or version.project_id != project.id:
        raise HTTPException(404, "版本不存在")
    key = (version.manifest or {}).get(f"{kind}_key")
    if not key:
        raise HTTPException(404, "文件不存在")
    path = storage.path(key)
    if not path.is_file():
        raise HTTPException(404, "文件不存在")
    return FileResponse(path, media_type=media_type, filename=f"{project.title}{extension}",
                        headers={"Cache-Control": "private, no-store"})


@router.delete("/{project_id}")
def delete_project(project_id: str, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    p = db.query(MusicProject).filter_by(
        id=project_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).with_for_update().first()
    if not p:
        raise HTTPException(404, "作品不存在")
    assets = db.query(MusicAsset).filter_by(project_id=p.id)
    for asset in assets:
        enqueue(db, asset.storage_key, "delete_project", ctx)
    assets.delete(synchronize_session=False)
    db.query(AgentSession).filter_by(project_id=p.id).update({"project_id": None})
    db.query(Task).filter_by(project_id=p.id).update({"project_id": None})
    db.query(MusicVersion).filter_by(project_id=p.id).delete(synchronize_session=False)
    db.delete(p)
    db.commit()
    return {"message": "已删除"}


@router.post("/{project_id}/versions/{version_id}/activate")
def activate(project_id: str, version_id: str,
             ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    try:
        return activate_version(db, ctx.user_id, project_id, version_id, tenant_id=ctx.tenant_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


def _payload(p: MusicProject) -> dict:
    return {
        "id": p.id, "title": p.title, "topic": p.topic,
        "status": p.status, "head_version_id": p.head_version_id,
        "revision": p.revision,
        "audio_url": f"/api/v1/projects/{p.id}/audio",
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }
