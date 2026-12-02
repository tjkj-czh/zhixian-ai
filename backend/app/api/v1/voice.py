"""声音 API v1：上传分析 / 音域测试 / 画像 / 推荐。"""
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import get_current_user_id
from ...domain.models import VoiceProfile, VoiceSample, User, uid
from ...gateways import storage
from ...services import analyze, analyze_range_test, recommend

router = APIRouter(prefix="/voice", tags=["声音"])


@router.post("/upload")
async def upload_voice(
    audio: UploadFile = File(...),
    name: str = Form("我的声色"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if not (audio.filename or "").lower().endswith((".wav", ".wave")):
        raise HTTPException(400, "目前支持 WAV 格式")
    data = await audio.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "文件过大（上限 20MB）")
    try:
        features = analyze(data)
    except Exception as exc:
        raise HTTPException(400, f"音频分析失败：{exc}")

    user = db.query(User).get(user_id)
    storage_key = storage.save(data, "voice-samples", ".wav")
    profile = VoiceProfile(
        id=uid(), tenant_id=user.tenant_id, user_id=user_id, name=name[:120],
        profile_version="1.0", source="upload",
        min_midi=features["min_midi"], max_midi=features["max_midi"],
        voice_type=features["voice_type"], confidence=features["confidence"],
        features=features, consent_scope={"analyze": True, "synthesize": False, "train": False},
    )
    db.add(profile)
    db.flush()
    db.add(VoiceSample(id=uid(), tenant_id=user.tenant_id, user_id=user_id,
                       profile_id=profile.id, filename=audio.filename or "voice.wav",
                       storage_key=storage_key, duration=features.get("duration"),
                       quality_flags={"clipping": False, "noise": False}))
    db.commit()
    return {"profile": _payload(profile)}


@router.post("/range-test")
def range_test(
    data: dict,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    hits = data.get("hits", [])
    if not isinstance(hits, list):
        raise HTTPException(400, "hits 必须为数组")
    try:
        features = analyze_range_test(hits, float(data.get("brightness", .5)))
    except Exception as exc:
        raise HTTPException(400, str(exc))
    user = db.query(User).get(user_id)
    profile = VoiceProfile(
        id=uid(), tenant_id=user.tenant_id, user_id=user_id,
        name=str(data.get("name", "音域测试"))[:120], profile_version="1.0", source="test",
        min_midi=features["min_midi"], max_midi=features["max_midi"],
        voice_type=features["voice_type"], confidence=features["confidence"],
        features=features, consent_scope={"analyze": True, "synthesize": False, "train": False},
    )
    db.add(profile)
    db.commit()
    return {"profile": _payload(profile)}


@router.get("/profiles")
def list_profiles(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    items = db.query(VoiceProfile).filter_by(user_id=user_id).order_by(VoiceProfile.created_at.desc()).all()
    return {"profiles": [_payload(p) for p in items]}


@router.get("/profiles/{profile_id}")
def get_profile(profile_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    p = db.query(VoiceProfile).filter_by(id=profile_id, user_id=user_id).first()
    if not p:
        raise HTTPException(404, "画像不存在")
    return {"profile": _payload(p)}


@router.get("/profiles/{profile_id}/recommend")
def get_recommend(profile_id: str, topic: str = "其他",
                  user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    p = db.query(VoiceProfile).filter_by(id=profile_id, user_id=user_id).first()
    if not p:
        raise HTTPException(404, "画像不存在")
    return recommend(p.features or {}, topic)


def _payload(p: VoiceProfile) -> dict:
    return {
        "id": p.id, "name": p.name, "source": p.source,
        "profile_version": p.profile_version,
        "min_midi": p.min_midi, "max_midi": p.max_midi,
        "voice_type": p.voice_type, "confidence": p.confidence,
        "features": p.features or {}, "consent_scope": p.consent_scope or {},
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }
