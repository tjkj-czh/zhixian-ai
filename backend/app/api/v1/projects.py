"""项目/创作 API v1：作品库 / 生成 / 修改 / 版本 / 任务。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import get_current_user_id
from ...domain.models import User, VoiceProfile, MusicProject, MusicVersion, Task, uid
from ...services import compose, revise, activate_version
from ...schemas import SongSpec

router = APIRouter(prefix="/projects", tags=["创作"])


class ComposeIn(BaseModel):
    topic: str = "风景"
    clues: str = ""
    style: str = ""
    bpm: int | None = None
    key: str | None = None
    route: str = "fast"
    constraint_level: str = "best_effort"
    voice_profile_id: str | None = None


class ReviseIn(BaseModel):
    instruction: str = Field(min_length=1, max_length=500)


@router.post("/compose")
def create_composition(data: ComposeIn,
                       user_id: str = Depends(get_current_user_id),
                       db: Session = Depends(get_db)):
    user = db.query(User).get(user_id)
    profile = None
    if data.voice_profile_id:
        profile = db.query(VoiceProfile).filter_by(id=data.voice_profile_id, user_id=user_id).first()

    style = data.style
    bpm = data.bpm
    if not style or not bpm:
        from ...services import recommend
        features = profile.features or {} if profile else {}
        rec = recommend(features, data.topic)
        top = rec["recommendations"][0] if rec["recommendations"] else {"style": "抒情流行", "bpm": 88}
        style = style or top["style"]
        bpm = bpm or top["bpm"]

    spec_data = {
        "project_id": uid(), "topic": data.topic, "genre": style, "tempo": bpm,
        "key": data.key or "C", "route": data.route, "constraint_level": data.constraint_level,
    }
    try:
        result = compose(db, user_id, user.tenant_id, spec_data, profile)
    except Exception as exc:
        raise HTTPException(400, f"创作失败：{exc}")
    result["clues"] = data.clues
    return result


@router.get("")
def list_projects(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    items = db.query(MusicProject).filter_by(user_id=user_id).order_by(MusicProject.updated_at.desc()).all()
    return {"projects": [_payload(p) for p in items]}


@router.get("/{project_id}")
def get_project(project_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    p = db.query(MusicProject).filter_by(id=project_id, user_id=user_id).first()
    if not p:
        raise HTTPException(404, "作品不存在")
    versions = db.query(MusicVersion).filter_by(project_id=project_id).order_by(MusicVersion.version_no).all()
    data = _payload(p)
    data["versions"] = [{
        "id": v.id, "version_no": v.version_no, "parent_ids": v.parent_ids,
        "change_note": v.change_note, "qc_status": v.qc_status,
        "is_current": v.id == p.head_version_id,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    } for v in versions]
    head = next((v for v in versions if v.id == p.head_version_id), None)
    if head:
        data["lyrics"] = head.manifest.get("lyrics")
        data["score"] = head.manifest.get("score")
        data["spec"] = head.manifest.get("spec")
    return {"project": data}


@router.post("/{project_id}/revise")
def revise_project(project_id: str, data: ReviseIn,
                   user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    user = db.query(User).get(user_id)
    try:
        return revise(db, user_id, user.tenant_id, project_id, data.instruction)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    except Exception as exc:
        raise HTTPException(400, f"修改失败：{exc}")


@router.get("/{project_id}/audio")
def project_audio(project_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    from fastapi.responses import FileResponse
    from ...gateways import storage
    project = db.query(MusicProject).filter_by(id=project_id, user_id=user_id).first()
    if not project:
        raise HTTPException(404, "作品不存在")
    version = db.query(MusicVersion).get(project.head_version_id)
    if not version:
        raise HTTPException(404, "版本不存在")
    key = (version.manifest or {}).get("audio_key", "")
    path = storage.path(key)
    if not path.exists():
        raise HTTPException(404, "音频不存在")
    return FileResponse(str(path), media_type="audio/wav", filename=f"{project.title}.wav")


@router.delete("/{project_id}")
def delete_project(project_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    p = db.query(MusicProject).filter_by(id=project_id, user_id=user_id).first()
    if not p:
        raise HTTPException(404, "作品不存在")
    db.delete(p)
    db.commit()
    return {"message": "已删除"}


@router.post("/{project_id}/versions/{version_id}/activate")
def activate(project_id: str, version_id: str,
             user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    try:
        return activate_version(db, user_id, project_id, version_id)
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
