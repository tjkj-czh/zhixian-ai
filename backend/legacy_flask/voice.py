"""声音 API：上传音频分析 / 音域测试 / 档案 CRUD。"""
import os
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, send_from_directory
from ..extensions import db
from ..models import VoiceProfile
from ..services.audio_analysis import analyze_voice_file, analyze_range_test
from ..services.recommender import recommend
from ..utils import admin_or_self_required

voice_bp = Blueprint("voice", __name__)
ALLOWED_EXT = {".wav", ".wave"}


def _secure_name(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    return uuid.uuid4().hex + (ext if ext in ALLOWED_EXT else ".wav")


@voice_bp.route("/upload", methods=["POST"])
@admin_or_self_required
def upload_voice():
    from flask import g
    file = request.files.get("audio")
    if not file or not file.filename:
        return jsonify({"error": "请选择音频文件"}), 400
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXT:
        return jsonify({"error": "目前支持 WAV 格式（可用 Audacity/手机录音导出为 WAV）"}), 400

    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], _secure_name(file.filename))
    file.save(save_path)
    try:
        features = analyze_voice_file(save_path)
    except Exception as exc:
        os.remove(save_path)
        return jsonify({"error": f"音频分析失败：{exc}"}), 400

    name = str(request.form.get("name", "")).strip() or "我的声色"
    profile = VoiceProfile(
        user_id=g.current_user.id, name=name[:120], source="upload",
        min_midi=features["min_midi"], max_midi=features["max_midi"],
        voice_type=features.get("voice_type"), brightness=features.get("brightness"),
        warmth=features.get("warmth"), stability=features.get("stability"),
    )
    features["file"] = os.path.basename(save_path)
    profile.set_features(features)
    db.session.add(profile)
    db.session.commit()
    return jsonify({"message": "分析完成", "profile": profile.to_dict()}), 201


@voice_bp.route("/range-test", methods=["POST"])
@admin_or_self_required
def range_test():
    from flask import g
    data = request.get_json(silent=True) or {}
    hits = data.get("hits") or []
    if not isinstance(hits, list):
        return jsonify({"error": "hits 必须是音高数组"}), 400
    try:
        features = analyze_range_test(hits, float(data.get("brightness", 0.5)))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

    profile = VoiceProfile(
        user_id=g.current_user.id,
        name=str(data.get("name", "")).strip()[:120] or "音域测试",
        source="test", min_midi=features["min_midi"], max_midi=features["max_midi"],
        voice_type=features.get("voice_type"), brightness=features.get("brightness"),
        warmth=features.get("warmth"), stability=features.get("stability"),
    )
    profile.set_features(features)
    db.session.add(profile)
    db.session.commit()
    return jsonify({"message": "音域测试完成", "profile": profile.to_dict()}), 201


@voice_bp.route("/profiles", methods=["GET"])
@admin_or_self_required
def list_profiles():
    from flask import g
    items = VoiceProfile.query.filter_by(user_id=g.current_user.id).order_by(VoiceProfile.created_at.desc()).all()
    return jsonify({"profiles": [p.to_dict() for p in items]})


@voice_bp.route("/profiles/<int:pid>", methods=["GET"])
@admin_or_self_required
def get_profile(pid):
    from flask import g
    p = VoiceProfile.query.filter_by(id=pid, user_id=g.current_user.id).first_or_404()
    return jsonify({"profile": p.to_dict()})


@voice_bp.route("/profiles/<int:pid>/recommend", methods=["GET"])
@admin_or_self_required
def get_recommendation(pid):
    from flask import g
    p = VoiceProfile.query.filter_by(id=pid, user_id=g.current_user.id).first_or_404()
    from flask import request as req
    topic = req.args.get("topic", "其他")
    result = recommend(p.get_features() or p.to_dict(), topic)
    return jsonify(result)


@voice_bp.route("/profiles/<int:pid>", methods=["DELETE"])
@admin_or_self_required
def delete_profile(pid):
    from flask import g
    p = VoiceProfile.query.filter_by(id=pid, user_id=g.current_user.id).first_or_404()
    db.session.delete(p)
    db.session.commit()
    return jsonify({"message": "已删除"})
