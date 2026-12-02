"""声音模块请求/响应契约（Pydantic v2）。

所有越界、非有限数值、超长数组在这里被拒绝，进入业务层前即完成校验。
"""
from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

MIDI_MIN, MIDI_MAX = 24.0, 108.0


class RangeNote(BaseModel):
    """智能检测的单个音高测量。"""
    midi: float = Field(ge=MIDI_MIN, le=MIDI_MAX)
    confidence: float = Field(ge=0.0, le=1.0)
    duration: float = Field(ge=0.0, le=30.0)
    deviation_cents: float | None = Field(default=None, ge=-400.0, le=400.0)

    @field_validator("midi", "confidence", "duration", "deviation_cents")
    @classmethod
    def finite(cls, v):
        if v is not None and not math.isfinite(float(v)):
            raise ValueError("必须为有限数值")
        return v


class RangeTestIn(BaseModel):
    """音域测试：人工自评与智能检测是两种不同来源，不可混为一谈。"""
    mode: Literal["manual_assessment", "live_pitch_test"] = "manual_assessment"
    name: str = Field(default="音域测试", max_length=120)
    notes: list[float] | None = Field(default=None, description="人工自评：用户可稳定唱出的音高")
    hits: list[float | RangeNote] | None = Field(default=None, description="兼容旧字段；智能模式必须为测量对象")
    engine_version: str | None = Field(default=None, max_length=40)
    brightness: float | None = Field(default=None, description="已废弃：不再接受前端伪造值")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = "".join(ch for ch in v if ch.isprintable()).strip()
        return v[:120] or "音域测试"

    @field_validator("notes")
    @classmethod
    def check_notes(cls, v):
        if v is None:
            return v
        if len(v) > 24:
            raise ValueError("人工自评最多 24 个音高")
        for n in v:
            if not math.isfinite(float(n)):
                raise ValueError("音高必须为有限数值")
            if not (MIDI_MIN <= float(n) <= MIDI_MAX):
                raise ValueError(f"音高超出范围（{MIDI_MIN:.0f}–{MIDI_MAX:.0f}）")
        return v

    @model_validator(mode="after")
    def check_mode_payload(self):
        if self.mode == "manual_assessment":
            raw = self.notes if self.notes is not None else self.hits
            if raw is None:
                raise ValueError("人工自评需要提供 notes")
            notes: list[float] = []
            for item in raw:
                if isinstance(item, RangeNote):
                    notes.append(item.midi)
                elif isinstance(item, (int, float)):
                    notes.append(float(item))
                else:
                    raise ValueError("人工自评的 notes 只能为数字音高")
            if not (2 <= len(notes) <= 24):
                raise ValueError("人工自评需要 2–24 个音高")
            for n in notes:
                if not math.isfinite(float(n)) or not (MIDI_MIN <= float(n) <= MIDI_MAX):
                    raise ValueError(f"音高必须为 {MIDI_MIN:.0f}–{MIDI_MAX:.0f} 的有限数值")
            self.notes = notes
        else:
            if not self.hits:
                raise ValueError("智能检测需要提供 hits")
            if len(self.hits) > 40:
                raise ValueError("智能检测最多 40 个音高")
            parsed: list[RangeNote] = []
            for item in self.hits:
                if isinstance(item, RangeNote):
                    parsed.append(item)
                elif isinstance(item, (int, float)):
                    raise ValueError("智能检测的 hits 必须包含 confidence 与 duration，不能只传音高")
                else:  # pragma: no cover - Pydantic 已拦截
                    raise ValueError("hits 元素格式不正确")
            if len(parsed) < 2:
                raise ValueError("智能检测至少需要 2 个有效音高")
            self.hits = parsed
        return self


class VoiceProfileOut(BaseModel):
    id: str
    name: str
    source: str
    measurement_source: str | None
    profile_version: str
    algorithm_version: str | None
    min_midi: float
    max_midi: float
    comfort_min_midi: float | None
    comfort_max_midi: float | None
    voice_type: str | None
    confidence: float | None
    features: dict
    data_quality: dict
    consent_scope: dict
    measured_at: str | None
    created_at: str | None


class HandoffParams(BaseModel):
    """推荐 → 创作的正式交接对象。"""
    voice_profile_id: str
    profile_version: str
    measurement_source: str | None
    topic: str
    recommended_style: str
    bpm: int = Field(ge=40, le=200)
    key: str
    mode: Literal["major", "minor"]
    min_midi: float
    max_midi: float
    comfortable_range: dict
    rule_score: float = Field(ge=0.0, le=1.0)
    basis: list[str] = Field(default_factory=list)
