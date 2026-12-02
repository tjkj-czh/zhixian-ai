"""作品库 API：列表 / 详情 / 删除 / 版本切换 / 音频服务。"""
import os
from flask import Blueprint, request, jsonify, current_app, g, send_from_directory, abort
from ..extensions import db
from ..models import Song, SongVersion
from ..utils import admin_or_self_required

works_bp = Blueprint("works", __name__)


@works_bp.route("/works", methods=["GET"])
@admin_or_self_required
def list_works():
    songs = Song.query.filter_by(user_id=g.current_user.id).order_by(Song.updated_at.desc()).all()
    return jsonify({"works": [s.to_dict(include_lyrics=False) for s in songs]})


@works_bp.route("/works/<int:song_id>", methods=["GET"])
@admin_or_self_required
def get_work(song_id):
    song = Song.query.filter_by(id=song_id, user_id=g.current_user.id).first_or_404()
    data = song.to_dict()
    data["versions"] = [v.to_dict() for v in song.versions]
    return jsonify({"work": data})


@works_bp.route("/works/<int:song_id>", methods=["DELETE"])
@admin_or_self_required
def delete_work(song_id):
    song = Song.query.filter_by(id=song_id, user_id=g.current_user.id).first_or_404()
    db.session.delete(song)
    db.session.commit()
    return jsonify({"message": "作品已删除"})


@works_bp.route("/works/<int:song_id>/versions", methods=["GET"])
@admin_or_self_required
def list_versions(song_id):
    song = Song.query.filter_by(id=song_id, user_id=g.current_user.id).first_or_404()
    return jsonify({"versions": [v.to_dict() for v in song.versions]})


@works_bp.route("/works/<int:song_id>/versions/<int:version_id>/activate", methods=["POST"])
@admin_or_self_required
def activate_version(song_id, version_id):
    song = Song.query.filter_by(id=song_id, user_id=g.current_user.id).first_or_404()
    version = SongVersion.query.filter_by(id=version_id, song_id=song.id).first_or_404()
    song.current_version_id = version.id
    song.set_lyrics(version.get_lyrics())
    if version.audio_path:
        song.audio_path = version.audio_path
    db.session.commit()
    return jsonify({"message": f"已切换到 V{version.version_no}", "song": song.to_dict()})


@works_bp.route("/audio/<path:filename>", methods=["GET"])
def serve_audio(filename):
    """音频文件服务（带文件名白名单校验，防目录穿越）。"""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        abort(404)
    if not filename.endswith(".wav"):
        abort(404)
    return send_from_directory(current_app.config["AUDIO_FOLDER"], filename)
