"""创作编排服务：SongSpec → 歌词 → ScoreIR → 渲染 → 不可变版本。

V2.0 原则：所有阶段输出结构化可版本化数据；非破坏式版本（不可变资产 + 可变 HEAD）。
"""
from __future__ import annotations
import json
import uuid

from sqlalchemy.orm import Session

from ..core.config import settings
from ..domain.models import (
    MusicProject, MusicVersion, MusicAsset, VoiceProfile, AuditLog, uid, now,
)
from ..gateways import storage
from ..schemas import SongSpec, LyricsIR, LyricsSection, LyricsLine, ScoreIR, Track, Note, ChangeSet
from . import lyrics_service, audio_synth, recommender
from .audio_analysis import midi_to_name


def _voice_info(profile: VoiceProfile | None) -> dict | None:
    if not profile:
        return None
    return {
        "voice_type": profile.voice_type,
        "min_note": midi_to_name(profile.min_midi),
        "max_note": midi_to_name(profile.max_midi),
    }


def _build_lyrics_ir(lyrics: dict, project_id: str) -> LyricsIR:
    sections = []
    for si, sec in enumerate(lyrics["sections"]):
        lines = []
        for li, text in enumerate(sec["lines"]):
            lines.append(LyricsLine(
                line_id=f"L{si+1}-{li+1}", text=text,
                target_beat=float(li * 4),
            ))
        sections.append(LyricsSection(section_id=f"S{si+1}", type=sec["type"], lines=lines))
    return LyricsIR(project_id=project_id, locale="zh-CN", sections=sections)


def _build_score_ir(lyrics: dict, project_id: str, spec: SongSpec) -> ScoreIR:
    notes = []
    tick = 0
    step = spec.ppq if hasattr(spec, "ppq") else 480
    for si, sec in enumerate(lyrics["sections"]):
        chorus = "副歌" in sec["type"]
        for li, text in enumerate(sec["lines"]):
            base = spec.range_min + (12 if chorus else 0)
            pitch = int(max(spec.range_min, min(spec.range_max, base + (li % 5) * 2)))
            notes.append(Note(
                note_id=f"N{si+1}-{li+1}", start_tick=tick, duration_tick=step,
                pitch=pitch, velocity=90 if chorus else 75,
                lyric_ref=f"L{si+1}-{li+1}", source="generated",
            ))
            tick += step * 2
    return ScoreIR(
        project_id=project_id, ppq=480,
        tempo_map=[{"tick": 0, "bpm": spec.tempo}],
        meter_map=[{"tick": 0, "meter": spec.meter}],
        tracks=[Track(track_id="T1", name="主旋律", instrument="piano", notes=notes)],
    )


def compose(db: Session, user_id: str, tenant_id: str, spec_data: dict,
            profile: VoiceProfile | None) -> dict:
    """完整创作：生成歌词/曲谱/音频，写入不可变版本。"""
    spec = SongSpec(**spec_data)
    project_id = spec.project_id or uid()

    # 调性/速度决策
    if profile:
        key_info = recommender.choose_key(profile.min_midi, profile.max_midi, spec.topic)
        if not spec_data.get("key") or spec_data.get("key") == "C":
            spec.key = key_info["key"]
            spec.mode = key_info["mode"]
        spec.range_min = int(profile.min_midi)
        spec.range_max = int(profile.max_midi)
    if not spec_data.get("topic") or spec.topic == "风景":
        pass

    lyrics, engine = lyrics_service.generate(
        spec.topic, spec_data.get("clues", ""), spec.genre, spec.tempo,
        _voice_info(profile), spec.key,
    )
    lyrics["key"] = spec.key
    lyrics_ir = _build_lyrics_ir(lyrics, project_id)
    score_ir = _build_score_ir(lyrics, project_id, spec)

    # 确定性渲染
    wav_bytes, synth_info = audio_synth.render(
        lyrics, key=spec.key, is_minor=(spec.mode == "minor"),
        bpm=spec.tempo, style=spec.genre,
    )
    storage_key = storage.save(wav_bytes, "audio", ".wav")

    # 项目
    project = MusicProject(
        id=project_id, tenant_id=tenant_id, user_id=user_id,
        title=lyrics["title"][:200], topic=spec.topic, status="finished",
    )
    db.add(project)
    db.flush()

    # 不可变版本 1
    version = MusicVersion(
        project_id=project.id, version_no=1, parent_ids=[],
        manifest={
            "spec": spec.model_dump(),
            "lyrics": lyrics_ir.model_dump(),
            "score": score_ir.model_dump(),
            "audio_key": storage_key,
        },
        change_note="初始创作", qc_status="passed",
    )
    db.add(version)
    db.flush()

    asset = MusicAsset(
        tenant_id=tenant_id, project_id=project.id, version_id=version.id,
        kind="audio", storage_key=storage_key, size_bytes=len(wav_bytes),
        source_type="generated",
    )
    db.add(asset)
    project.head_version_id = version.id
    project.revision = 1
    db.add(AuditLog(tenant_id=tenant_id, actor_id=user_id, action="compose", target=project.id))
    db.commit()

    return _project_payload(project, version, lyrics, engine, synth_info)


def revise(db: Session, user_id: str, tenant_id: str, project_id: str,
           instruction: str) -> dict:
    """局部修改：基于 HEAD 生成新版本（不改旧资产）。"""
    project = db.query(MusicProject).filter_by(
        id=project_id, user_id=user_id, tenant_id=tenant_id).first()
    if not project:
        raise ValueError("PROJECT_NOT_FOUND")
    head = db.query(MusicVersion).filter_by(id=project.head_version_id).first()
    if not head:
        raise ValueError("HEAD_NOT_FOUND")
    manifest = head.manifest or {}
    lyrics = manifest.get("lyrics", {})
    # LyricsIR -> 简单 dict
    plain = _ir_to_plain(lyrics)
    new_lyrics, engine = lyrics_service.revise(plain, instruction)

    spec = SongSpec(**manifest["spec"])
    wav_bytes, synth_info = audio_synth.render(
        new_lyrics, key=spec.key, is_minor=(spec.mode == "minor"),
        bpm=spec.tempo, style=spec.genre,
    )
    storage_key = storage.save(wav_bytes, "audio", ".wav")
    version_no = head.version_no + 1

    new_lyrics_ir = _build_lyrics_ir(new_lyrics, project.id)
    new_score_ir = _build_score_ir(new_lyrics, project.id, spec)
    version = MusicVersion(
        project_id=project.id, version_no=version_no, parent_ids=[head.id],
        manifest={
            "spec": spec.model_dump(),
            "lyrics": new_lyrics_ir.model_dump(),
            "score": new_score_ir.model_dump(),
            "audio_key": storage_key,
        },
        change_note=instruction[:500], qc_status="passed",
    )
    db.add(version)
    db.flush()
    db.add(MusicAsset(
        tenant_id=tenant_id, project_id=project.id, version_id=version.id,
        kind="audio", storage_key=storage_key, size_bytes=len(wav_bytes), source_type="generated",
    ))
    project.head_version_id = version.id
    project.revision += 1
    project.title = new_lyrics.get("title", project.title)[:200]
    project.updated_at = now()
    db.add(AuditLog(tenant_id=tenant_id, actor_id=user_id, action="revise", target=project.id,
                    details={"version": version_no, "instruction": instruction[:200]}))
    db.commit()
    return _project_payload(project, version, new_lyrics, engine, synth_info)


def activate_version(db: Session, user_id: str, project_id: str, version_id: str,
                     tenant_id: str | None = None) -> dict:
    q = db.query(MusicVersion).join(MusicProject).filter(
        MusicVersion.id == version_id,
        MusicVersion.project_id == project_id,
        MusicProject.user_id == user_id,
    )
    if tenant_id:
        q = q.filter(MusicProject.tenant_id == tenant_id)
    version = q.first()
    if not version:
        raise ValueError("VERSION_NOT_FOUND")
    project = db.get(MusicProject, project_id)
    if not project or project.user_id != user_id or (tenant_id and project.tenant_id != tenant_id):
        raise ValueError("PROJECT_NOT_FOUND")
    project.head_version_id = version.id
    project.revision += 1
    db.commit()
    return {"message": f"已切换到 V{version.version_no}", "head_version_id": version.id}


def _ir_to_plain(ir: dict) -> dict:
    sections = []
    for sec in ir.get("sections", []):
        sections.append({
            "type": sec.get("type", "段落"),
            "lines": [ln.get("text", "") if isinstance(ln, dict) else str(ln) for ln in sec.get("lines", [])],
        })
    return {
        "title": "作品", "topic": "", "clues": "", "style": "", "mood": "", "bpm": 88,
        "sections": sections or [{"type": "主歌1", "lines": []}],
    }


def _project_payload(project, version, lyrics, engine, synth_info) -> dict:
    manifest = version.manifest or {}
    audio_key = manifest.get("audio_key", "")
    return {
        "id": project.id,
        "title": project.title,
        "topic": project.topic,
        "status": project.status,
        "head_version_id": project.head_version_id,
        "revision": project.revision,
        "version_no": version.version_no,
        "audio_url": f"/api/v1/assets/{audio_key}" if audio_key else None,
        "lyrics": lyrics,
        "score": manifest.get("score"),
        "spec": manifest.get("spec"),
        "engine": engine,
        "synth": synth_info,
        "created_at": project.created_at.isoformat() if project.created_at else None,
    }
