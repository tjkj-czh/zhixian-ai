"""声音档案、歌曲、版本模型。"""
import json
from datetime import datetime
from ..extensions import db


class VoiceProfile(db.Model):
    """一次声色分析/音域测试的结果。"""
    __tablename__ = "voice_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False, default="我的声音")
    source = db.Column(db.String(20), nullable=False, default="upload")  # upload | test

    min_midi = db.Column(db.Float, nullable=False, default=60.0)
    max_midi = db.Column(db.Float, nullable=False, default=72.0)
    voice_type = db.Column(db.String(40), nullable=True)
    brightness = db.Column(db.Float, nullable=True)   # 0~1 音色明亮度
    warmth = db.Column(db.Float, nullable=True)       # 0~1 温暖度
    stability = db.Column(db.Float, nullable=True)    # 0~1 音准稳定性
    features_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    songs = db.relationship("Song", backref="voice_profile", lazy=True)

    def set_features(self, data: dict) -> None:
        self.features_json = json.dumps(data, ensure_ascii=False)

    def get_features(self) -> dict:
        try:
            return json.loads(self.features_json) if self.features_json else {}
        except (ValueError, TypeError):
            return {}

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "source": self.source,
            "min_midi": round(self.min_midi, 1),
            "max_midi": round(self.max_midi, 1),
            "voice_type": self.voice_type,
            "brightness": self.brightness,
            "warmth": self.warmth,
            "stability": self.stability,
            "features": self.get_features(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Song(db.Model):
    """一首作品；当前生效版本由 current_version_id 指向。"""
    __tablename__ = "songs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    voice_profile_id = db.Column(db.Integer, db.ForeignKey("voice_profiles.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False, default="未命名作品")
    topic = db.Column(db.String(40), nullable=False, default="风景")
    clues = db.Column(db.Text, nullable=True)
    style = db.Column(db.String(80), nullable=True)
    mood = db.Column(db.String(80), nullable=True)
    bpm = db.Column(db.Integer, nullable=True, default=88)
    key_name = db.Column(db.String(20), nullable=True, default="C")
    lyrics_json = db.Column(db.Text, nullable=True)
    audio_path = db.Column(db.String(500), nullable=True)
    current_version_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="draft")  # draft | finished
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    versions = db.relationship("SongVersion", backref="song", lazy=True,
                               cascade="all, delete-orphan", order_by="SongVersion.version_no")

    def set_lyrics(self, data) -> None:
        self.lyrics_json = json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data

    def get_lyrics(self):
        try:
            return json.loads(self.lyrics_json) if self.lyrics_json else None
        except (ValueError, TypeError):
            return None

    def to_dict(self, include_lyrics: bool = True):
        data = {
            "id": self.id,
            "title": self.title,
            "topic": self.topic,
            "clues": self.clues,
            "style": self.style,
            "mood": self.mood,
            "bpm": self.bpm,
            "key": self.key_name,
            "voice_profile_id": self.voice_profile_id,
            "audio_url": "/api/audio/" + self.audio_path if self.audio_path else None,
            "current_version_id": self.current_version_id,
            "version_count": len(self.versions),
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_lyrics:
            data["lyrics"] = self.get_lyrics()
        return data


class SongVersion(db.Model):
    """版本快照：记录每次歌词修改后的完整结构。"""
    __tablename__ = "song_versions"

    id = db.Column(db.Integer, primary_key=True)
    song_id = db.Column(db.Integer, db.ForeignKey("songs.id"), nullable=False, index=True)
    version_no = db.Column(db.Integer, nullable=False)
    lyrics_json = db.Column(db.Text, nullable=True)
    audio_path = db.Column(db.String(500), nullable=True)
    change_note = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_lyrics(self, data) -> None:
        self.lyrics_json = json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data

    def get_lyrics(self):
        try:
            return json.loads(self.lyrics_json) if self.lyrics_json else None
        except (ValueError, TypeError):
            return None

    def to_dict(self):
        return {
            "id": self.id,
            "song_id": self.song_id,
            "version_no": self.version_no,
            "lyrics": self.get_lyrics(),
            "audio_url": "/api/audio/" + self.audio_path if self.audio_path else None,
            "change_note": self.change_note,
            "is_current": self.song.current_version_id == self.id if self.song else False,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
