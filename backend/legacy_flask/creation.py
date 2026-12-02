"""创作 API：题材作词作曲 → 成品 → 修改。"""
import os
import uuid
import shutil
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, g
from ..extensions import db
from ..models import VoiceProfile, Song, SongVersion
from ..services.llm_service import generate_lyrics, revise_lyrics
from ..services.audio_synth import synthesize
from ..services.recommender import choose_key
from ..services.audio_analysis import midi_to_name
from ..utils import admin_or_self_required

creation_bp = Blueprint("creation", __name__)


def _voice_info(profile):
    if not profile:
        return None
    return {
        "voice_type": profile.voice_type,
        "min_note": midi_to_name(profile.min_midi),
        "max_note": midi_to_name(profile.max_midi),
    }


@creation_bp.route("/compose", methods=["POST"])
@admin_or_self_required
def compose():
    """一步生成：题材 + 线索 → 歌词 → 音频 → 持久化 Song + Version。"""
    data = request.get_json(silent=True) or {}
    topic = str(data.get("topic", "风景")).strip() or "风景"
    clues = str(data.get("clues", "")).strip()
    style = str(data.get("style", "")).strip()
    bpm = int(data.get("bpm") or 0)
    profile_id = data.get("voice_profile_id")
    profile = None
    if profile_id:
        profile = VoiceProfile.query.filter_by(id=int(profile_id), user_id=g.current_user.id).first()

    # 未提供曲风/BPM 时基于声线推荐
    if not style or not bpm:
        from ..services.recommender import recommend
        rec = recommend((profile.get_features() or profile.to_dict()) if profile else {}, topic)
        top = rec["recommendations"][0] if rec["recommendations"] else {"style": "抒情流行", "bpm": 88}
        style = style or top["style"]
        bpm = bpm or top["bpm"]

    key_info = choose_key(profile.min_midi if profile else 60,
                          profile.max_midi if profile else 72, topic=topic)
    key = str(data.get("key") or key_info["key"])

    lyrics, engine = generate_lyrics(topic, clues, style, bpm, _voice_info(profile), key)
    lyrics["key"] = key

    # 合成成品
    filename = f"song_{uuid.uuid4().hex}.wav"
    audio_path = os.path.join(current_app.config["AUDIO_FOLDER"], filename)
    synth_info = {}
    try:
        synth_info = synthesize(lyrics, audio_path, key=key,
                                is_minor=key_info["is_minor"], bpm=bpm, style=style)
    except Exception as exc:
        current_app.logger.exception("音频合成失败")
        if os.path.exists(audio_path):
            os.remove(audio_path)
        return jsonify({"error": f"音频合成失败：{exc}"}), 500

    song = Song(
        user_id=g.current_user.id, voice_profile_id=profile.id if profile else None,
        title=lyrics["title"][:200], topic=topic, clues=clues, style=lyrics["style"],
        mood=lyrics.get("mood"), bpm=lyrics.get("bpm", bpm), key_name=key,
        audio_path=filename, status="finished",
    )
    song.set_lyrics(lyrics)
    db.session.add(song)
    db.session.flush()

    version = SongVersion(song_id=song.id, version_no=1, audio_path=filename,
                          change_note="初始创作")
    version.set_lyrics(lyrics)
    db.session.add(version)
    db.session.flush()
    song.current_version_id = version.id
    db.session.commit()

    result = song.to_dict()
    result["engine"] = engine
    result["synth"] = synth_info
    result["key_info"] = key_info
    return jsonify({"message": "创作完成", "song": result}), 201


@creation_bp.route("/songs/<int:song_id>/revise", methods=["POST"])
@admin_or_self_required
def revise(song_id):
    """段落级修改：基于指令生成新版本并重新合成音频。"""
    data = request.get_json(silent=True) or {}
    instruction = str(data.get("instruction", "")).strip()
    if not instruction:
        return jsonify({"error": "请填写修改要求"}), 400

    song = Song.query.filter_by(id=song_id, user_id=g.current_user.id).first_or_404()
    lyrics = song.get_lyrics()
    if not lyrics:
        return jsonify({"error": "作品歌词数据缺失"}), 400

    new_lyrics, engine = revise_lyrics(lyrics, instruction)
    key = song.key_name or "C"
    is_minor = (song.mood and any(k in song.mood for k in ("悲", "壮", "沉"))) or song.topic in ("战争", "悲壮", "思乡")

    filename = f"song_{uuid.uuid4().hex}.wav"
    audio_path = os.path.join(current_app.config["AUDIO_FOLDER"], filename)
    try:
        synthesize(new_lyrics, audio_path, key=key, is_minor=bool(is_minor),
                   bpm=song.bpm or 88, style=song.style or "抒情流行")
    except Exception as exc:
        current_app.logger.exception("修改后音频合成失败")
        if os.path.exists(audio_path):
            os.remove(audio_path)
        return jsonify({"error": f"音频合成失败：{exc}"}), 500

    next_no = max((v.version_no for v in song.versions), default=0) + 1
    version = SongVersion(song_id=song.id, version_no=next_no, audio_path=filename,
                          change_note=instruction[:500])
    version.set_lyrics(new_lyrics)
    db.session.add(version)
    db.session.flush()

    song.set_lyrics(new_lyrics)
    song.title = new_lyrics.get("title", song.title)[:200]
    song.audio_path = filename
    song.current_version_id = version.id
    db.session.commit()

    result = song.to_dict()
    result["engine"] = engine
    result["version"] = version.to_dict()
    return jsonify({"message": f"已生成 V{next_no}", "song": result}), 201
