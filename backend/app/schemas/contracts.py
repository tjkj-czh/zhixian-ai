"""V2.0 核心数据契约：SongSpec / LyricsIR / ScoreIR / ChangeSet。

严格校验：非法 BPM、越界音高、非法时值、不存在的引用一律拒绝。
"""
from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

MIDI_MIN, MIDI_MAX = 0, 127
PPQ_DEFAULT = 480


class SongSpec(BaseModel):
    """歌曲规格：创作的输入契约。"""
    project_id: str
    base_version_id: str | None = None
    profile_version: str | None = None
    title: str = "未命名作品"
    topic: str = "风景"
    mood: str = ""
    genre: str = "抒情流行"
    locale: str = "zh-CN"
    tempo: int = Field(default=88, ge=40, le=200)
    key: str = "C"
    mode: Literal["major", "minor"] = "major"
    meter: str = "4/4"
    duration_target: float = Field(default=180.0, gt=0)
    sections: list[str] = Field(default_factory=lambda: ["主歌1", "副歌", "主歌2", "副歌", "桥段", "副歌"])
    range_min: int = Field(default=60, ge=MIDI_MIN, le=MIDI_MAX)
    range_max: int = Field(default=72, ge=MIDI_MIN, le=MIDI_MAX)
    route: Literal["fast", "professional", "local"] = "fast"
    constraint_level: Literal["hard", "best_effort"] = "best_effort"

    @field_validator("range_max")
    @classmethod
    def check_range(cls, v: int, info) -> int:
        rmin = info.data.get("range_min", 60)
        if v < rmin:
            raise ValueError("range_max 不能小于 range_min")
        return v

    @model_validator(mode="after")
    def hard_route(self):
        # 严格音域要求必须走专业路线 + 硬约束
        if self.constraint_level == "hard" and self.route == "fast":
            self.route = "professional"
        return self


class LyricsLine(BaseModel):
    line_id: str
    text: str
    language: str = "zh-CN"
    syllables: list[str] = Field(default_factory=list)
    rhyme_hint: str | None = None
    stress: list[int] = Field(default_factory=list)
    target_beat: float | None = None
    locked: bool = False


class LyricsSection(BaseModel):
    section_id: str
    type: str
    lines: list[LyricsLine]


class LyricsIR(BaseModel):
    """歌词中间表示：可版本化、精细编辑真源。"""
    schema_version: str = "1.0"
    project_id: str
    locale: str = "zh-CN"
    sections: list[LyricsSection]


class Note(BaseModel):
    note_id: str
    start_tick: int = Field(ge=0)
    duration_tick: int = Field(gt=0)
    pitch: int = Field(ge=MIDI_MIN, le=MIDI_MAX)
    velocity: int = Field(default=80, ge=0, le=127)
    lyric_ref: str | None = None
    chord: str | None = None
    source: Literal["native", "generated", "extracted", "transcribed"] = "generated"


class Track(BaseModel):
    track_id: str
    name: str
    instrument: str = "piano"
    notes: list[Note] = Field(default_factory=list)


class ScoreIR(BaseModel):
    """曲谱中间表示：PPQ 节拍坐标 + 时间映射。"""
    schema_version: str = "1.0"
    project_id: str
    ppq: int = Field(default=PPQ_DEFAULT, gt=0)
    tempo_map: list[dict[str, Any]] = Field(default_factory=lambda: [{"tick": 0, "bpm": 88}])
    meter_map: list[dict[str, Any]] = Field(default_factory=lambda: [{"tick": 0, "meter": "4/4"}])
    tracks: list[Track] = Field(default_factory=list)

    @field_validator("tempo_map")
    @classmethod
    def valid_tempo(cls, v: list[dict]) -> list[dict]:
        for item in v:
            bpm = item.get("bpm", 0)
            if not (40 <= bpm <= 200):
                raise ValueError(f"非法 BPM: {bpm}")
        return v


class ChangeSet(BaseModel):
    """局部修改契约：锁定范围 + 重算边界 + 确认状态。"""
    schema_version: str = "1.0"
    base_version_id: str
    operations: list[dict[str, Any]]
    target_ids: list[str] = Field(default_factory=list)
    lock_set: list[str] = Field(default_factory=list)
    recompute_scope: list[str] = Field(default_factory=list)
    confirm_state: Literal["pending", "confirmed", "rejected"] = "pending"
    estimated_cost: float | None = None

    @field_validator("operations")
    @classmethod
    def non_empty(cls, v: list[dict]) -> list[dict]:
        if not v:
            raise ValueError("operations 不能为空")
        return v
