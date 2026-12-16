"""创作编排服务：SongSpec → 歌词 → ScoreIR → 渲染 → 不可变版本。

V2.0 原则：所有阶段输出结构化可版本化数据；非破坏式版本（不可变资产 + 可变 HEAD）。
"""
from __future__ import annotations
from hashlib import sha256
from datetime import timedelta
import logging
import re
import inspect

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..core.database import SessionLocal
from ..domain.models import (
    MusicProject, MusicVersion, MusicAsset, VoiceProfile, AuditLog, StorageCleanupTask, uid, now,
)
from ..gateways import storage
from ..schemas import SongSpec, LyricsIR, LyricsSection, LyricsLine, ScoreIR, Track, Note
from . import arrangement, audio_synth, lyrics_service, project_covers, score_render
from ..gateways import vocal_music
from .audio_analysis import midi_to_name

log = logging.getLogger(__name__)


def revision_requests_vocals(instruction: str) -> bool:
    if re.search(r"(?:纯音乐|纯器乐|不要人声|无人声|不要演唱|去掉人声|去除人声)", instruction):
        return False
    return bool(re.search(r"(?:演唱|人声|歌声|歌手|独唱|合唱|咬字|唱腔|男声|女声|多人唱|声音.{0,6}唱)", instruction))


def _render_vocals(spec, plan, brief, lyrics, progress):
    """Call both the current and legacy renderer adapters during rollout."""
    renderer = vocal_music.render
    if "progress" in inspect.signature(renderer).parameters:
        return renderer(spec, plan, lyrics, progress=progress)
    return renderer(spec, plan, brief, lyrics)


def _voice_info(profile: VoiceProfile | None) -> dict | None:
    if not profile:
        return None
    return {
        "profile_version": profile.profile_version,
        "measurement_source": arrangement.profile_measurement_source(profile),
        "voice_type": profile.voice_type,
        "min_note": midi_to_name(profile.min_midi),
        "max_note": midi_to_name(profile.max_midi),
        "range_midi": [round(profile.min_midi), round(profile.max_midi)],
        "comfort_midi": ([round(profile.comfort_min_midi), round(profile.comfort_max_midi)]
                          if profile.comfort_min_midi is not None and profile.comfort_max_midi is not None else None),
        "brightness": ((profile.features or {}).get("brightness")
                       if arrangement.profile_measurement_source(profile) == "uploaded_audio" else None),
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


def _lyrics_structure(lyrics: dict) -> list[dict] | None:
    """Return the supported plan shape for the final lyrics, if one exists."""
    sections = lyrics.get("sections", [])
    structure = [{"type": section.get("type"), "line_count": len(section.get("lines", []))}
                 for section in sections if isinstance(section, dict) and section.get("lines")]
    try:
        return lyrics_service._planned_structure(structure)
    except ValueError:
        return None


def _sync_plan_lyric_structure(plan, lyrics: dict) -> None:
    """Keep the saved production plan aligned with the lyrics sent to ACE."""
    structure = _lyrics_structure(lyrics)
    plan.lyric_structure = ([arrangement.PlannedLyricSection.model_validate(section)
                             for section in structure] if structure else None)


def _preserve_accompaniment_direction(plan, previous_plan: dict) -> None:
    """Keep the prior style, lead color, and production caption for a full-song revision."""
    previous = arrangement.Plan.model_validate(previous_plan)
    plan.style = previous.style
    plan.lead = previous.lead
    plan.vocal_caption = previous.vocal_caption


def _requests_lyric_restructure(instruction: str) -> bool:
    markers = (
        "改结构", "调整结构", "调整段落", "重排段落", "调整段落顺序", "段落顺序",
        "调整段落数量", "删掉副歌", "删去副歌", "去掉副歌", "取消副歌", "不要副歌",
        "增加副歌", "加副歌", "增加桥段", "增加一段桥段", "添加桥段", "添加一段桥段",
        "加上桥段", "加一段", "增加段落", "新增段落", "再加一段", "删掉一段",
        "删去一段", "删减段落",
        "缩短整首", "扩展整首", "增加尾声", "删除尾声", "缩短主歌", "扩展副歌",
    )
    return any(marker in instruction for marker in markers)


def _legacy_score(lyrics: dict, spec: SongSpec) -> ScoreIR:
    notes = []
    for si, section in enumerate(lyrics["sections"], 1):
        chorus = "副歌" in section["type"]
        for li, _ in enumerate(section["lines"]):
            pitch = min(spec.range_max, spec.range_min + (12 if chorus else 0) + (li % 5) * 2)
            notes.append(Note(note_id=f"N{si}-{li+1}", start_tick=len(notes)*960, duration_tick=480,
                              pitch=pitch, velocity=90 if chorus else 75, lyric_ref=f"L{si}-{li+1}"))
    return ScoreIR(project_id=spec.project_id, tempo_map=[{"tick": 0, "bpm": spec.tempo}],
                   meter_map=[{"tick": 0, "meter": spec.meter}],
                   tracks=[Track(track_id="T1", name="主旋律", instrument="piano", notes=notes)])


def _publish(db, project, version, files, audit, finish=None, *, artwork_brief=None):
    keys = []
    cleanup_ids = []
    try:
        db.add(project)
        db.flush()
        db.add(version)
        db.flush()
        manifest = dict(version.manifest)
        for kind, suffix, content in files:
            if finish:
                key = f"audio/{uid()}{suffix}"
                cleanup_id = uid()
                # The cleanup record survives an abrupt exit before the version transaction commits.
                with SessionLocal.begin() as outbox:
                    outbox.add(StorageCleanupTask(id=cleanup_id, tenant_id=project.tenant_id, user_id=project.user_id,
                                                  storage_key=key, reason="uncommitted_composition",
                                                  next_attempt_at=now() + timedelta(hours=1)))
                cleanup_ids.append(cleanup_id)
                keys.append(key)
                storage.write(key, content)
            else:
                key = storage.save(content, "audio", suffix)
                keys.append(key)
            manifest[f"{kind}_key"] = key
            db.add(MusicAsset(tenant_id=project.tenant_id, project_id=project.id, version_id=version.id,
                              kind=kind, storage_key=key, size_bytes=len(content), source_type="generated",
                              sha256=sha256(content).hexdigest()))
        version.manifest = manifest
        project.head_version_id = version.id
        project.revision += 1
        db.add(audit)
        if artwork_brief is not None and project_covers.image_provider(db):
            project_covers.enqueue_cover(db, project, version, artwork_brief)
        if finish:
            finish(project, version)
            db.execute(delete(StorageCleanupTask).where(StorageCleanupTask.id.in_(cleanup_ids)))
        db.commit()
    except Exception:
        db.rollback()
        for key in keys:
            try:
                storage.delete(key)
            except OSError:
                log.exception("Could not remove uncommitted composition asset")
        raise


def compose(db: Session, user_id: str, tenant_id: str, spec_data: dict,
            profile: VoiceProfile | None, *, finish=None, progress=None) -> dict:
    """完整创作：生成歌词/曲谱/音频，写入不可变版本。"""
    spec = SongSpec(**spec_data)
    spec.project_id = spec.project_id or uid()

    brief = spec_data.get("clues", "").strip()
    if progress:
        progress("GENERATING_LYRICS")
    plan, composer = arrangement.make_plan(spec, brief, vocal=bool(spec_data.get("vocal")), profile=profile)
    style = arrangement.STYLE_MAP[plan.style]
    key_from_brief = re.search(r"(?<![A-Za-z])([A-Ga-g][#b♯♭]?)\s*(大调|小调|major\b|minor\b)", brief, re.I)
    bpm_from_brief = re.search(r"(?<!\d)(\d{2,3})\s*BPM(?![A-Za-z])", brief, re.I)
    spec.genre = style.label
    spec.title = plan.title
    if "tempo" not in spec_data:
        proposed_bpm = int(bpm_from_brief.group(1)) if bpm_from_brief else style.bpm
        if not 40 <= proposed_bpm <= 200:
            raise ValueError("速度须在 40–200 BPM")
        spec.tempo = proposed_bpm
    if not spec_data.get("mode"):
        if key_from_brief:
            spec.mode = "minor" if key_from_brief.group(2).lower() in ("小调", "minor") else "major"
        else:
            spec.mode = style.mode
    if not spec_data.get("key"):
        if key_from_brief:
            spec.key = key_from_brief.group(1)
        elif profile:
            spec.key = arrangement.choose_vocal_key(spec, profile, style)
        else:
            spec.key = "A" if spec.mode == "minor" else "C"
    spec.key = arrangement.normalize_key(spec.key)
    spec.profile_version = profile.profile_version if profile else None
    lyrics, engine = ({"title": plan.title, "sections": []}, composer)
    if spec_data.get("instrumental") and spec.route != "local":
        spec.meter = "6/8" if style.rhythm == "folk" else "4/4"
    if not spec_data.get("instrumental"):
        if spec_data.get("vocal"):
            if spec.route == "local":
                raise ValueError("完整演唱歌词需要对话模型，请选择智能或专业创作")
            lyrics, engine = lyrics_service.generate_vocal(
                spec, brief, voice_info=arrangement.lyric_voice_info(plan.voice_profile),
                vocal_direction=plan.vocal_caption,
                structure_plan=plan.lyric_structure, hook_concept=plan.hook_concept or "")
        else:
            lyrics, engine = lyrics_service.generate(spec.topic, brief, spec.genre, spec.tempo,
                                                     _voice_info(profile), spec.key, local=spec.route == "local")
        if "《" in brief and "》" in brief:
            lyrics["title"] = plan.title
        lyrics.update(style=spec.genre, bpm=spec.tempo, mood=spec.mood or lyrics.get("mood", ""))
    spec.title = lyrics["title"]
    if spec_data.get("vocal"):
        spec.meter = "6/8" if style.rhythm == "folk" else "4/4"
        spec.sections = [section["type"] for section in lyrics["sections"]]
        if progress:
            progress("RENDERING_VOCALS")
        wav, synth = _render_vocals(spec, plan, brief, lyrics, progress)
        spec.duration_target = synth["duration"]
        if progress:
            progress("SAVING_ASSETS")
        return _create_version(db, user_id, tenant_id, spec, lyrics, None, wav, synth,
                               engine, {"style": style.label, "plan": plan.model_dump(), "composer": composer,
                                        "voice_fit": arrangement.voice_fit_record(profile, plan.voice_profile, style),
                                        "vocal_brief": brief},
                               None, finish, brief)
    if spec_data.get("instrumental") and spec.route != "local":
        spec.sections = ["前奏", "主歌", "副歌", "主歌2", "副歌", "桥段", "最终副歌", "尾声"]
        if progress:
            progress("RENDERING_AUDIO")
        wav, synth = vocal_music.render_instrumental(spec, plan, brief, progress=progress)
        spec.duration_target = synth["duration"]
        if progress:
            progress("SAVING_ASSETS")
        return _create_version(db, user_id, tenant_id, spec, lyrics, None, wav, synth,
                               engine, {"style": style.label, "plan": plan.model_dump(), "composer": composer,
                                        "instrumental_brief": brief},
                               None, finish, brief)
    if progress:
        progress("BUILDING_SCORE")
    score_ir, credit = arrangement.build_score(spec, plan, brief, profile)
    _link_lyrics(score_ir, lyrics, credit)
    credit.update({"composer": composer, "plan": plan.model_dump()})
    midi = score_render.midi_bytes(score_ir)
    if progress:
        progress("RENDERING_AUDIO")
    wav_bytes, synth_info = score_render.render(score_ir, midi)
    spec.duration_target = synth_info["duration"]
    spec.sections = [section["name"] for section in credit["sections"]]

    if progress:
        progress("SAVING_ASSETS")
    return _create_version(db, user_id, tenant_id, spec, lyrics, score_ir, wav_bytes, synth_info,
                           engine, credit, midi, finish, brief)


def _create_version(db, user_id, tenant_id, spec, lyrics, score, wav, synth, engine, credit, midi, finish, brief):
    lyrics["key"] = spec.key
    project = MusicProject(
        id=spec.project_id, tenant_id=tenant_id, user_id=user_id,
        title=lyrics["title"][:200], topic=spec.topic, status="finished", revision=0,
    )
    manifest = {"spec": spec.model_dump(), "lyrics": _build_lyrics_ir(lyrics, project.id).model_dump(),
                "score": score.model_dump() if score is not None else None, "synth": synth, "engine": engine,
                "cover_brief": brief}
    files = [("audio", ".wav", wav)]
    if credit:
        manifest["arrangement"] = credit
    if midi:
        files.append(("midi", ".mid", midi))
    version = MusicVersion(
        project_id=project.id, version_no=1, parent_ids=[], manifest=manifest,
        change_note="初始创作", qc_status="passed",
    )
    _publish(db, project, version, files,
             AuditLog(tenant_id=tenant_id, actor_id=user_id, action="compose", target=project.id), finish,
             artwork_brief=brief)
    return _project_payload(project, version, lyrics, engine, synth)


def revise(db: Session, user_id: str, tenant_id: str, project_id: str,
           instruction: str, *, sections=None, base_version_id=None, finish=None, progress=None,
           vocal_requested=False) -> dict:
    """局部修改：基于 HEAD 生成新版本（不改旧资产）。"""
    project = db.query(MusicProject).filter_by(
        id=project_id, user_id=user_id, tenant_id=tenant_id).with_for_update().first()
    if not project:
        raise ValueError("PROJECT_NOT_FOUND")
    head = db.query(MusicVersion).filter_by(id=project.head_version_id).first()
    if not head:
        raise ValueError("HEAD_NOT_FOUND")
    if base_version_id and head.id != base_version_id:
        raise ValueError("VERSION_CHANGED")
    manifest = head.manifest or {}
    spec = SongSpec(**manifest["spec"])
    plain = _ir_to_plain(manifest.get("lyrics", {}), spec)
    credit = manifest.get("arrangement") or {}
    vocal_requested = vocal_requested or (sections is None and revision_requests_vocals(instruction))
    vocal = vocal_requested or (manifest.get("synth") or {}).get("audio_kind") == "vocal_mix"
    if vocal_requested:
        if spec.route == "local":
            spec.route = "fast"
    brief = manifest.get("cover_brief") or credit.get("vocal_brief") or project_covers.original_brief(db, project)
    plain["clues"] = brief
    plan = None
    composer = credit.get("composer", "rules")
    if sections is None:
        requested_mood = arrangement.mood_feedback(instruction)
        if requested_mood:
            spec.mood = requested_mood
        keep_accompaniment_style = any(term in instruction for term in (
            "保留现有伴奏风格", "保持现有伴奏风格", "保留现在的伴奏风格", "保持现在的伴奏风格"))
        requested_style = arrangement.match_style(instruction)
        if requested_style:
            keep_accompaniment_style = False
        revised_style = requested_style
        if revised_style:
            spec.genre = revised_style.label
        revised_brief = brief + "\n最新改稿要求（优先执行）：" + instruction
        saved_profile_plan = None
        if vocal:
            saved_voice_profile = (credit.get("plan") or {}).get("voice_profile")
            if saved_voice_profile:
                saved_profile_plan = arrangement.VocalProfilePlan.model_validate(saved_voice_profile)
        plan, composer = arrangement.make_plan(
            spec, revised_brief, vocal=vocal, voice_profile_plan=saved_profile_plan)
        if keep_accompaniment_style and credit.get("plan"):
            _preserve_accompaniment_direction(plan, credit["plan"])
        style = arrangement.STYLE_MAP[plan.style]
        spec.genre = style.label
        tempo = re.search(r"(?<!\d)(\d{2,3})\s*BPM(?![A-Za-z])", instruction, re.I)
        if tempo:
            spec.tempo = int(tempo.group(1))
            if not 40 <= spec.tempo <= 200:
                raise ValueError("速度须在 40–200 BPM")
        elif revised_style:
            spec.tempo = style.bpm
        key = re.search(r"(?<![A-Za-z])([A-Ga-g][#b♯♭]?)\s*(大调|小调|major\b|minor\b)", instruction, re.I)
        if key:
            spec.key = arrangement.normalize_key(key.group(1))
            spec.mode = "minor" if key.group(2).lower() in ("小调", "minor") else "major"
        elif revised_style:
            spec.mode = style.mode
        brief = revised_brief
        plain.update(style=spec.genre, bpm=spec.tempo, mood=spec.mood)
    if progress:
        progress("GENERATING_LYRICS")
    if sections is not None:
        new_lyrics, engine = {**plain, "sections": sections}, "manual"
    elif vocal:
        saved_structure = _lyrics_structure(plain) or (credit.get("plan") or {}).get("lyric_structure")
        restructure_requested = _requests_lyric_restructure(instruction)
        if restructure_requested and plan and plan.lyric_structure:
            saved_structure = plan.lyric_structure
        new_lyrics, engine = lyrics_service.generate_vocal(
            spec, brief, revision=(plain, instruction),
            voice_info=arrangement.lyric_voice_info(plan.voice_profile) if plan else None,
            vocal_direction=plan.vocal_caption if plan else "",
            structure_plan=saved_structure,
            hook_concept=plan.hook_concept or "" if plan else "")
    elif any(section["lines"] for section in plain["sections"]):
        new_lyrics, engine = lyrics_service.revise(plain, instruction, local=spec.route == "local")
    else:
        new_lyrics, engine = lyrics_service.generate(spec.topic, instruction, spec.genre, spec.tempo,
                                                     key=spec.key, local=spec.route == "local")
        new_lyrics["title"] = project.title
    if progress:
        progress("BUILDING_SCORE")
    if vocal:
        score = None
        spec.meter = "6/8" if arrangement.STYLE_BY_NAME.get(spec.genre, arrangement.STYLE_MAP["pop"]).rhythm == "folk" else "4/4"
        if progress:
            progress("RENDERING_VOCALS")
        plan = plan or arrangement.Plan.model_validate(credit["plan"])
        _sync_plan_lyric_structure(plan, new_lyrics)
        wav_bytes, synth_info = _render_vocals(spec, plan, brief, new_lyrics, progress)
        credit = {**credit, "plan": plan.model_dump(), "composer": composer,
                  "style": spec.genre, "vocal_brief": brief}
        spec.duration_target = synth_info["duration"]
        spec.sections = [section["type"] for section in new_lyrics["sections"]]
        files = (("audio", ".wav", wav_bytes),)
    elif credit:
        if plan is not None:
            profile = db.query(VoiceProfile).filter_by(user_id=user_id, tenant_id=tenant_id,
                                                       profile_version=spec.profile_version).first() if spec.profile_version else None
            score, credit = arrangement.build_score(spec, plan, brief, profile)
            credit.update({"composer": composer, "plan": plan.model_dump()})
        else:
            score = ScoreIR.model_validate(manifest["score"])
        _link_lyrics(score, new_lyrics, credit)
        midi = score_render.midi_bytes(score)
        if progress:
            progress("RENDERING_AUDIO")
        wav_bytes, synth_info = score_render.render(score, midi)
        spec.duration_target = synth_info["duration"]
        spec.sections = [section["name"] for section in credit["sections"]]
        files = (("audio", ".wav", wav_bytes), ("midi", ".mid", midi))
    else:
        score = _legacy_score(new_lyrics, spec)
        if progress:
            progress("RENDERING_AUDIO")
        wav_bytes, synth_info = audio_synth.render(new_lyrics, key=spec.key, is_minor=spec.mode == "minor",
                                                  bpm=spec.tempo, style=spec.genre)
        files = (("audio", ".wav", wav_bytes),)
    version_no = (db.query(MusicVersion.version_no).filter_by(project_id=project.id)
                  .order_by(MusicVersion.version_no.desc()).first()[0] + 1)

    new_lyrics_ir = _build_lyrics_ir(new_lyrics, project.id)
    spec.title = new_lyrics.get("title") or project.title
    version = MusicVersion(
        project_id=project.id, version_no=version_no, parent_ids=[head.id],
        manifest={
            "spec": spec.model_dump(),
            "lyrics": new_lyrics_ir.model_dump(),
            "score": score.model_dump() if score is not None else None,
            "arrangement": credit,
            "synth": synth_info,
            "engine": engine,
            "cover_brief": brief,
        },
        change_note=instruction[:500], qc_status="passed",
    )
    project.title = spec.title[:200]
    project.updated_at = now()
    if progress:
        progress("SAVING_ASSETS")
    _publish(db, project, version, files,
             AuditLog(tenant_id=tenant_id, actor_id=user_id, action="revise", target=project.id,
                      details={"version": version_no, "instruction": instruction[:200]}), finish)
    return _project_payload(project, version, new_lyrics, engine, synth_info)


def _link_lyrics(score: ScoreIR, lyrics: dict, arrangement_info: dict):
    melody = score.tracks[0].notes
    for note in melody:
        note.lyric_ref = None
    # Link each available sung phrase to its lyric line while preserving the score's pitches and timing.
    numerator, denominator = map(int, score.meter_map[0]["meter"].split("/"))
    bar_ticks = score.ppq * numerator * 4 // denominator
    phrases = [(section["start_bar"], section["bars"]) for section in arrangement_info["sections"]
               if section["name"] in ("主歌", "过渡", "副歌")]
    bars = [bar for start, length in phrases for bar in range(start, start + length)]
    refs = [f"L{si}-{li}" for si, section in enumerate(lyrics["sections"], 1)
            for li, _ in enumerate(section["lines"], 1)]
    for bar, reference in zip(bars, refs):
        for note in melody:
            if note.start_tick // bar_ticks == bar:
                note.lyric_ref = reference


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
    project = db.get(MusicProject, project_id, with_for_update=True, populate_existing=True)
    if not project or project.user_id != user_id or (tenant_id and project.tenant_id != tenant_id):
        raise ValueError("PROJECT_NOT_FOUND")
    project.head_version_id = version.id
    old_title = (version.manifest.get("spec") or {}).get("title")
    if old_title and old_title != "未命名作品":
        project.title = old_title[:200]
    project.revision += 1
    db.commit()
    return {"message": f"已切换到 V{version.version_no}", "head_version_id": version.id}


def _ir_to_plain(ir: dict, spec: SongSpec) -> dict:
    sections = []
    for sec in ir.get("sections", []):
        sections.append({
            "type": sec.get("type", "段落"),
            "lines": [ln.get("text", "") if isinstance(ln, dict) else str(ln) for ln in sec.get("lines", [])],
        })
    return {
        "title": spec.title, "topic": spec.topic, "clues": "", "style": spec.genre, "mood": spec.mood, "bpm": spec.tempo,
        "sections": sections or [{"type": "主歌1", "lines": []}],
    }


def saved_result(project: MusicProject, version: MusicVersion) -> dict:
    manifest = version.manifest
    spec = SongSpec.model_validate(manifest["spec"])
    result = _project_payload(project, version, _ir_to_plain(manifest["lyrics"], spec),
                              manifest.get("engine"), manifest.get("synth", {}))
    return {**result, "title": spec.title, "head_version_id": version.id, "revision": 1}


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
        "midi_url": f"/api/v1/projects/{project.id}/midi?version_id={version.id}" if manifest.get("midi_key") else None,
        "lyrics": lyrics,
        "score": manifest.get("score"),
        "spec": manifest.get("spec"),
        "arrangement": manifest.get("arrangement"),
        "engine": engine,
        "synth": synth_info,
        "created_at": project.created_at.isoformat() if project.created_at else None,
    }
