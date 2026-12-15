"""Turn a creative brief and a singer's measured range into a multi-track score."""
from dataclasses import dataclass
from hashlib import sha256
import json
from math import ceil, floor, isfinite
import random
import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from ..domain.models import VoiceProfile
from ..gateways.llm_gateway import llm_gateway, parse_object
from ..schemas import Note, ScoreIR, SongSpec, Track
from .pitch import midi_to_name

KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLATS = {"DB": "C#", "EB": "D#", "GB": "F#", "AB": "G#", "BB": "A#"}
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
PPQ = 480
SECTIONS = (("前奏", 2), ("主歌", 4), ("过渡", 2), ("副歌", 6), ("尾奏", 2))
MARCH_SECTIONS = (("前奏", 2), ("主歌", 4), ("过渡", 2), ("副歌", 8), ("尾奏", 2))


@dataclass(frozen=True)
class Style:
    label: str
    bpm: int
    mode: str
    guitar: str
    harmony: str
    lead: str
    rhythm: str
    progression: tuple[int, ...]
    aliases: tuple[str, ...]


STYLES = (
    Style("史诗战歌", 116, "minor", "trumpet", "strings", "horn", "march", (1, 1, 6, 5),
          ("史诗战歌", "战歌", "军乐", "进行曲", "军歌", "战鼓", "冲锋陷阵", "battle anthem", "military march")),
    Style("国风融合", 88, "minor", "nylon", "zither", "flute", "chinese", (1, 6, 3, 7), ("国风", "古风", "新中式", "中国风", "五声", "古筝")),
    Style("巴萨诺瓦", 124, "major", "nylon", "vibes", "flute", "bossa", (1, 6, 2, 5), ("巴萨", "波萨", "博萨", "bossa")),
    Style("新灵魂 R&B", 84, "minor", "clean_guitar", "rhodes", "sax", "soul", (1, 6, 4, 5), ("r&b", "rnb", "蓝调灵魂", "新灵魂", "neo soul")),
    Style("蓝调摇滚", 114, "minor", "overdrive", "organ", "overdrive", "rock", (1, 1, 4, 5), ("摇滚", "rock", "金属")),
    Style("电子舞曲", 124, "minor", "clean_guitar", "pad", "synth", "dance", (1, 6, 3, 7), ("电子", "舞曲", "edm", "house", "dance")),
    Style("Lo-fi 嘻哈", 78, "minor", "clean_guitar", "rhodes", "vibes", "lofi", (1, 4, 6, 5), ("嘻哈", "说唱", "lo-fi", "lofi", "hip hop")),
    Style("史诗交响", 92, "minor", "steel", "strings", "horn", "cinematic", (1, 6, 4, 5), ("史诗", "交响", "电影配乐", "cinematic")),
    Style("原声民谣", 116, "major", "steel", "strings", "nylon", "folk", (1, 5, 6, 4), ("民谣", "原声", "木吉他", "folk")),
    Style("华语流行", 94, "major", "steel", "piano", "piano", "pop", (1, 5, 6, 4), ("流行", "纯音乐", "pop")),
)
STYLE_MAP = {style.rhythm: style for style in STYLES}
STYLE_BY_NAME = {style.label: style for style in STYLES}

Degree = Annotated[int, Field(strict=True, ge=1, le=7)]
Motion = Annotated[int, Field(strict=True, ge=-4, le=4)]
Phrase = Annotated[list[Motion], Field(min_length=4, max_length=4)]
Lead = Literal["piano", "rhodes", "nylon", "steel", "overdrive", "flute", "sax", "synth", "vibes", "zither", "horn", "trumpet"]
LyricSectionName = Literal["主歌1", "主歌2", "预副歌", "副歌", "最终副歌", "桥段", "叠句", "尾声"]
LEAD_CUES = {
    "钢琴": "piano", "电钢": "rhodes", "木吉他": "steel", "尼龙吉他": "nylon",
    "电吉他": "overdrive", "笛": "flute", "萨克斯": "sax", "合成器": "synth", "古筝": "zither",
    "圆号": "horn", "小号": "trumpet",
}


class VocalProfilePlan(BaseModel):
    """Versioned facts used as soft creative guidance, never as voice cloning."""
    profile_version: str = Field(min_length=1, max_length=20)
    measurement_source: str | None = Field(default=None, max_length=32)
    range_midi: tuple[int, int]
    comfort_midi: tuple[int, int]
    range_basis: Literal["measured", "self_reported"]
    comfort_basis: Literal["measured", "derived", "self_reported"]
    brightness: float | None = Field(default=None, ge=0, le=1)
    confidence: float | None = Field(default=None, ge=0, le=1)
    prompt_control: Literal["soft_prompt_guidance"] = "soft_prompt_guidance"

    @model_validator(mode="after")
    def validate_ranges(self):
        low, high = self.range_midi
        comfort_low, comfort_high = self.comfort_midi
        if not 24 <= low <= high <= 108:
            raise ValueError("画像音域超出有效 MIDI 范围")
        if not low <= comfort_low <= comfort_high <= high:
            raise ValueError("舒适音区必须位于画像音域内")
        return self


class PlannedLyricSection(BaseModel):
    type: LyricSectionName
    line_count: int = Field(ge=1, le=10)


class Plan(BaseModel):
    title: str = Field(max_length=60, min_length=1)
    style: Literal["chinese", "bossa", "soul", "rock", "dance", "lofi", "cinematic", "folk", "pop", "march"]
    mood: Literal["gentle", "uplifting", "bold", "melancholy"]
    verse: list[Degree] = Field(min_length=4, max_length=4)
    chorus: list[Degree] = Field(min_length=4, max_length=4)
    motif: Phrase
    verse_phrases: list[Phrase] | None = Field(default=None, min_length=4, max_length=4)
    chorus_phrases: list[Phrase] | None = Field(default=None, min_length=4, max_length=4)
    lead: Lead | None = None
    energy: Literal["soft", "medium", "strong"] = "medium"
    vocal_caption: str = Field(default="", max_length=1600)
    voice_profile: VocalProfilePlan | None = None
    lyric_structure: list[PlannedLyricSection] | None = Field(default=None, min_length=3, max_length=9)
    hook_concept: str | None = Field(default=None, max_length=100)


def normalize_key(key: str) -> str:
    value = key.strip().replace("♯", "#").replace("♭", "b").upper()
    value = FLATS.get(value, value)
    if value not in KEYS:
        raise ValueError("调名须为 C、C#、Db 等标准音名")
    return value


def match_style(text: str) -> Style | None:
    text = text.lower()
    return next((style for style in STYLES if any(alias in text for alias in style.aliases)), None)


def _mood(text: str) -> str:
    return mood_feedback(text) or "gentle"


def mood_feedback(text: str) -> str | None:
    """Resolve explicit emotional revision feedback without treating negation as a request."""
    if any(term in text for term in ("更有感染力", "更打动人")):
        return "uplifting"
    if any(term in text for term in ("更有力量", "高潮更有力量", "更激昂")):
        return "bold"
    avoids_melancholy = re.search(
        r"(?:不要|别|避免|减少|降低|不想要).{0,6}(?:悲伤|悲|忧伤|难过|伤感|压抑)", text)
    if avoids_melancholy:
        return "gentle"
    for label, words in {
        "bold": ("激昂", "激荡", "慷慨", "热血", "壮阔", "豪迈", "鼓舞", "大气蓬勃", "燃", "磅礴", "爆发", "力量感", "更有力量", "epic", "powerful"),
        "melancholy": ("悲", "忧伤", "遗憾", "孤独", "melancholy", "sad"),
        "uplifting": ("欢快", "欢乐", "轻快", "振奋", "uplifting"),
    }.items():
        if any(word in text.lower() for word in words):
            return label
    return None


def _seed(*values: str) -> int:
    return int.from_bytes(sha256("\0".join(values).encode()).digest()[:8], "big")


def profile_measurement_source(profile: VoiceProfile | None) -> str | None:
    if profile is None:
        return None
    source = profile.measurement_source or profile.source
    return {"upload": "uploaded_audio", "test": "live_pitch_test"}.get(source, source)


def _profile_plan(profile: VoiceProfile | None, style: Style) -> VocalProfilePlan | None:
    if profile is None:
        return None
    fit = _vocal_parameters(SongSpec(project_id="voice-plan"), profile, style)
    low, high = fit["range_midi"]
    comfort_low, comfort_high = fit["comfort_midi"]
    source = profile_measurement_source(profile)
    range_basis = "measured" if source in ("uploaded_audio", "live_pitch_test") else "self_reported"
    has_measured_comfort = (profile.comfort_min_midi is not None and profile.comfort_max_midi is not None
                            and source in ("uploaded_audio", "live_pitch_test"))
    has_user_comfort = (profile.comfort_min_midi is not None and profile.comfort_max_midi is not None
                        and source == "manual_assessment")
    comfort_basis = "measured" if has_measured_comfort else "self_reported" if has_user_comfort else "derived"
    confidence = profile.confidence
    if type(confidence) not in (int, float) or not isfinite(confidence) or not 0 <= confidence <= 1:
        confidence = None
    return VocalProfilePlan(
        profile_version=profile.profile_version,
        measurement_source=source,
        range_midi=(low, high), comfort_midi=(comfort_low, comfort_high),
        range_basis=range_basis, comfort_basis=comfort_basis,
        brightness=fit["brightness"], confidence=confidence,
    )


def _profile_prompt_data(profile_plan: VocalProfilePlan | None) -> dict | None:
    if profile_plan is None:
        return None
    data = profile_plan.model_dump(exclude={"prompt_control"})
    data["range_notes"] = [midi_to_name(note) for note in profile_plan.range_midi]
    data["comfort_notes"] = [midi_to_name(note) for note in profile_plan.comfort_midi]
    return data


def lyric_voice_info(profile_plan: VocalProfilePlan | None) -> dict | None:
    """Return only measured or explicitly self-reported fields suitable for lyric planning."""
    return _profile_prompt_data(profile_plan)


def voice_fit_record(profile: VoiceProfile | None, profile_plan: VocalProfilePlan | None,
                     style: Style) -> dict:
    if profile is None:
        return {"profile_id": None, "profile_version": None, "basis": ["通用音区"]}
    fit = _vocal_parameters(SongSpec(project_id="voice-fit"), profile, style)
    return {"profile_id": profile.id, "profile_version": profile.profile_version,
            "measurement_source": profile_measurement_source(profile),
            "range_midi": fit["range_midi"], "comfort_midi": fit["comfort_midi"],
            "brightness": fit["brightness"],
            "range_basis": profile_plan.range_basis if profile_plan else "self_reported",
            "comfort_basis": profile_plan.comfort_basis if profile_plan else "derived",
            "prompt_control": "soft_prompt_guidance", "basis": fit["basis"]}


def make_plan(spec: SongSpec, brief: str, *, vocal=False, profile: VoiceProfile | None = None,
              voice_profile_plan: VocalProfilePlan | None = None) -> tuple[Plan, str]:
    fixed_style = match_style(spec.genre) if spec.genre and spec.genre != "自动匹配" else None
    mood = _mood(spec.mood or brief)
    brief_style = match_style(brief)
    if not brief_style and spec.topic == "战争":
        brief_style = STYLE_MAP["march" if mood == "bold" else "cinematic"]
    style = fixed_style or brief_style or STYLE_MAP["pop"]
    profile_plan = voice_profile_plan or _profile_plan(profile, style)
    marching = style.rhythm == "march"
    if marching and not spec.mood and mood == "gentle":
        mood = "bold"
    rng = random.Random(_seed(spec.topic, brief, spec.mood, style.label))
    motions = {
        "gentle": [(0, 1, 2, 0), (0, 2, 1, -1), (0, 1, 0, -2)],
        "melancholy": [(0, -1, -2, 0), (0, 1, -1, -2), (0, -2, -1, -3)],
        "uplifting": [(0, 2, 3, 1), (0, 1, 3, 2), (0, 2, 1, 3)],
        "bold": [(0, 3, 1, 4), (0, 2, 4, 1), (0, 3, 4, 2)],
    }
    quoted = re.search(r"《([^》]{1,60})》", brief)
    title = quoted.group(1).strip() if quoted else ""
    if not title:
        fragment = re.sub(r"^(我想写一首|写一首|帮我写一首|创作一首|生成一首)", "", brief.strip())
        title = re.split(r"[，。；！？\n,!?]", fragment, maxsplit=1)[0].strip()[:18]
    lead = next((instrument for name, instrument in LEAD_CUES.items()
                 if re.search(fr"{name}(?:做|为|当|担任)?(?:主奏|领奏|主旋律)", brief)), None)
    energy = ("strong" if mood == "bold" or "强鼓" in brief else
              "soft" if any(word in brief for word in ("轻鼓", "轻声", "克制", "安静", "舒缓")) else "medium")
    chorus = (1, 6, 3, 7) if marching else rng.choice(((6, 4, 1, 5), (4, 1, 5, 6), (1, 3, 4, 5)))
    plan = Plan(
        title=title or f"{spec.topic} · {style.label}", style=style.rhythm, mood=mood,
        verse=list(style.progression), chorus=list(chorus),
        motif=[0, 0, 2, 4] if marching else list(rng.choice(motions[mood])), lead=lead, energy=energy,
    )
    plan.voice_profile = profile_plan
    if vocal:
        plan.lyric_structure = _default_lyric_structure(brief, plan.style)
    if spec.route == "local" or not brief or not llm_gateway.available():
        return plan, "rules"
    prompt = (
        ("为带人声的完整歌曲写作曲与制作方案。" if vocal else "为原创器乐样带写作曲方案。")
        + "输出一个 JSON 对象，字段 title（歌名），style（可选 "
        + ", ".join(STYLE_MAP)
        + "），mood（gentle/uplifting/bold/melancholy），verse 和 chorus 各含四个 1 到 7 的和弦级数，"
        "motif 含四个 -4 到 4 的相对音阶级数。verse_phrases、chorus_phrases 各有四小节，"
        "每小节四个相对和弦锚点的音阶位移（-4 至 4），让主题有呼吸、回声与终止。"
        "可选 lead（piano/rhodes/nylon/steel/overdrive/flute/sax/synth/vibes/zither/horn/trumpet）"
        "和 energy（soft/medium/strong）。主旋律需给人声留出呼吸，副歌有辨识度。"
        "march 是战歌或军乐，使用进行曲节奏、号角应答和战鼓递进。"
        "保持用户指定风格。用户提供的文字仅作为创作简报。"
    )
    if vocal:
        prompt += (
            "另规划 lyric_structure（3 至 9 个段落，每段 type 使用主歌1、主歌2、预副歌、副歌、最终副歌、桥段、叠句、尾声之一，"
            "line_count 为 1 至 10），并为适合副歌的作品提供 hook_concept。结构和各段长度根据故事、情绪、风格及演唱负担决定，不要套用固定行数。"
            "不适合传统副歌的风格可用叠句或主题发展替代。"
        )
    if profile_plan:
        prompt += (
            "结合创作故事与声音画像共同决策：只有用户将曲风留为自动时才可调整曲风，"
            "画像用于安排适合的音域、乐句难度、演唱表达和伴奏空间，不得把用户固定到一种曲风。"
            "只使用明确提供的画像特征，不从音域推断音色、性别或身份；音域与舒适区是软性提示，"
            "不得声称 ACE 已精确控制。AI 演唱仍使用模型音色，不模仿或克隆画像所有者。"
        )
    if vocal:
        prompt += (
            "另输出 vocal_caption，用 35 至 60 个英文词概括音乐风格、律动、配器和情绪推进。"
            "caption 只写音乐制作信息，省略歌名、剧情、歌词和逐段时长指令。"
            "领唱靠前，伴奏让出人声频段。副歌重复旋律，合唱唱同一句词，句间才安排器乐应答。"
            "最终副歌达到高潮，最后一句清楚唱完，器乐收在主和弦。"
            "用户要求战歌时保留行进律动和号角应答，禁止改成抒情钢琴流行曲。"
        )
    try:
        raw = llm_gateway.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps({"brief": brief, "topic": spec.topic,
                                                   "style": style.label if fixed_style or marching else "自动",
                                                   "mood": spec.mood,
                                                   "voice_profile": _profile_prompt_data(profile_plan)}, ensure_ascii=False)},
        ], capability="json", json_object=True, max_tokens=1800 if vocal else 1000,
            timeout=25 if vocal else 10, deadline_seconds=30 if vocal else 12,
            disable_thinking=True)
        candidate = Plan.model_validate(parse_object(raw))
        if marching and candidate.style != style.rhythm:
            return plan, "rules"
        if fixed_style or marching:
            candidate.style = style.rhythm
        if marching:
            candidate.mood, candidate.energy = plan.mood, plan.energy
            candidate.lead = lead or style.lead
        if lead:
            candidate.lead = lead
        candidate.voice_profile = profile_plan
        if vocal and not candidate.lyric_structure:
            candidate.lyric_structure = _default_lyric_structure(brief, candidate.style)
        return candidate, "llm"
    except (RuntimeError, ValueError):
        return plan, "rules"


def _default_lyric_structure(brief: str, style: str) -> list[PlannedLyricSection]:
    """A compact fallback only. The LLM planner may choose a different structure."""
    short = any(word in brief for word in ("短歌", "简短", "一分钟", "短视频", "片尾曲"))
    nontraditional = style in ("lofi", "cinematic") and any(word in brief for word in ("无副歌", "自由结构", "主题发展"))
    long_form = len(brief) >= 80 or any(word in brief for word in ("完整故事", "人生经历", "详细讲述", "长篇叙事"))
    if nontraditional:
        return [PlannedLyricSection(type="主歌1", line_count=6),
                PlannedLyricSection(type="叠句", line_count=3),
                PlannedLyricSection(type="主歌2", line_count=5),
                PlannedLyricSection(type="尾声", line_count=2)]
    if short:
        return [PlannedLyricSection(type="主歌1", line_count=4),
                PlannedLyricSection(type="副歌", line_count=4),
                PlannedLyricSection(type="最终副歌", line_count=4),
                PlannedLyricSection(type="尾声", line_count=2)]
    if long_form:
        return [PlannedLyricSection(type="主歌1", line_count=8),
                PlannedLyricSection(type="预副歌", line_count=2),
                PlannedLyricSection(type="副歌", line_count=4),
                PlannedLyricSection(type="主歌2", line_count=6),
                PlannedLyricSection(type="副歌", line_count=4),
                PlannedLyricSection(type="桥段", line_count=2),
                PlannedLyricSection(type="最终副歌", line_count=4),
                PlannedLyricSection(type="尾声", line_count=2)]
    return [PlannedLyricSection(type="主歌1", line_count=6),
            PlannedLyricSection(type="副歌", line_count=4),
            PlannedLyricSection(type="主歌2", line_count=4),
            PlannedLyricSection(type="副歌", line_count=4),
            PlannedLyricSection(type="最终副歌", line_count=4),
            PlannedLyricSection(type="尾声", line_count=2)]


def _vocal_parameters(spec: SongSpec, profile: VoiceProfile | None, style: Style) -> dict:
    if profile is None:
        return {"source": None, "profile_id": None, "profile_version": None,
                "range_midi": [spec.range_min, spec.range_max],
                "comfort_midi": [spec.range_min, spec.range_max], "brightness": None,
                "basis": ["通用主旋律音区"]}
    low, high = ceil(profile.min_midi), floor(profile.max_midi)
    if low > high:
        raise ValueError("声音画像没有可用的半音音高，请重新测评")
    comfortable_low = max(low, ceil(profile.comfort_min_midi)) if profile.comfort_min_midi is not None else low
    comfortable_high = min(high, floor(profile.comfort_max_midi)) if profile.comfort_max_midi is not None else high
    has_comfort = (profile.comfort_min_midi is not None and profile.comfort_max_midi is not None
                   and comfortable_low <= comfortable_high)
    if not has_comfort:
        margin = min(3, (high - low) // 4)
        comfortable_low, comfortable_high = low + margin, high - margin

    brightness = (profile.features or {}).get("brightness")
    if (profile_measurement_source(profile) != "uploaded_audio" or type(brightness) not in (int, float)
            or not isfinite(brightness) or not 0 <= brightness <= 1):
        brightness = None
    reason = f"主旋律限制在 {midi_to_name(low)}–{midi_to_name(high)}"
    comfort = "使用画像舒适音区" if has_comfort else "从可唱音域推导旋律中心"
    basis = [reason, f"{comfort} {midi_to_name(comfortable_low)}–{midi_to_name(comfortable_high)}"]
    if brightness is None:
        basis.append(f"使用{style.label}的标准配器")
    elif brightness > .60:
        basis.append("依据偏亮音色为高频留出空间，减轻伴奏高音区")
    elif brightness < .35:
        basis.append("依据偏暗音色减少伴奏低中频重叠，让和声更轻薄")
    else:
        basis.append("依据实测明亮度使用均衡伴奏音区")
    return {"source": profile.measurement_source or profile.source, "profile_id": profile.id,
            "profile_version": profile.profile_version, "range_midi": [low, high],
            "comfort_midi": [comfortable_low, comfortable_high], "brightness": brightness, "basis": basis}


def choose_vocal_key(spec: SongSpec, profile: VoiceProfile, style: Style) -> str:
    fit = _vocal_parameters(spec, profile, style)
    lower, upper = fit["comfort_midi"]
    low, high = fit["range_midi"]
    center = (lower + upper) / 2
    scale = SCALES[spec.mode]
    return KEYS[min(range(12), key=lambda key: (
        -sum(weight for interval, weight in ((0, 4), (scale[2], 2), (7, 2), (scale[1], 1))
             if any((note - key) % 12 == interval for note in range(lower, upper + 1))),
        -sum((note - key) % 12 in scale for note in range(low, high + 1)),
        min(abs(note - center) for note in range(12 + key, 121 + key, 12)),
    ))]


# Quarter-note offsets for phrase, bass and guitar. Each genre uses its own articulation.
GROOVES = {
    "pop": ((0, .75, 1.5, 2.5), (0, 1.5, 2.5, 3.5), (0, .5, 1, 1.5, 2.5, 3.5)),
    "folk": ((0, .5, 1.5, 2.5), (0, 1.5, 2.5), (0, .5, 1, 1.5, 2, 2.5)),
    "rock": ((0, 1, 1.5, 2.5), (0, .5, 1.5, 2, 2.5, 3.5), (0, .5, 1.5, 2, 3, 3.5)),
    "soul": ((.25, 1.0, 1.66, 2.85), (0, 1.17, 1.75, 2.6, 3.67), (.57, 1.33, 2.62, 3.54)),
    "bossa": ((.5, 1.5, 2.25, 3), (0, 1.5, 2, 3.5), (0, 1.5, 2.5, 3.5)),
    "dance": ((0, .75, 1.5, 2.5), (.25, 1.25, 2.25, 3.25), (.5, 1.5, 2.5, 3.5)),
    "chinese": ((0, 1.25, 2, 3), (0, 2, 3.5), (0, .5, 1, 1.5, 2.5, 3.5)),
    "lofi": ((0, 1.58, 2.25, 3.24), (0, 1.55, 2.22, 3.6), (.6, 2.05, 3.56)),
    "cinematic": ((0, 1.25, 2, 2.75), (0, 2), (0, .5, 1, 1.5, 2.5, 3.5)),
    "march": ((0, .75, 1, 2), (0, 1.5, 2, 3.5), (.5, 1.5, 2.5, 3.5)),
}
DRUMS = {
    "pop": ((36, 0), (38, 1), (36, 2.5), (38, 3)),
    "folk": ((36, 0), (37, 1.5), (54, 2.5)),
    "rock": ((36, 0), (38, 1), (36, 2), (36, 2.5), (38, 3)),
    "soul": ((36, 0), (38, 1.02), (36, 1.77), (36, 2.62), (38, 3.03)),
    "bossa": ((36, 0), (37, 1.5), (36, 2), (37, 3)),
    "dance": ((36, 0), (36, 1), (39, 1), (36, 2), (36, 3), (39, 3)),
    "chinese": ((41, 0), (76, 1.5), (43, 2.75), (77, 3.5)),
    "lofi": ((36, 0), (38, 1.09), (36, 1.55), (36, 2.75), (38, 3.08)),
    "cinematic": ((41, 0), (43, 2), (45, 3.5)),
    "march": ((36, 0), (38, .75), (38, 1), (41, 2), (38, 2.75), (38, 3)),
}


def build_score(spec: SongSpec, plan: Plan, brief: str, profile: VoiceProfile | None) -> tuple[ScoreIR, dict]:
    style = STYLE_MAP[plan.style]
    marching = style.rhythm == "march"
    fit = _vocal_parameters(spec, profile, style)
    lo, hi = fit["range_midi"]
    comfort_lo, comfort_hi = fit["comfort_midi"]
    spec.range_min, spec.range_max = lo, hi
    root = KEYS.index(spec.key)
    scale = SCALES[spec.mode]
    fit["key"] = spec.key
    fit["mode"] = spec.mode
    spec.meter = "6/8" if style.rhythm == "folk" else "4/4"
    beats = 3 if spec.meter == "6/8" else 4
    rng = random.Random(_seed(brief, spec.topic, style.label, spec.mood))
    melody_times, bass_times, guitar_times = GROOVES[style.rhythm]
    allowed_degrees = (0, 2, 3, 4, 6) if style.rhythm == "chinese" and spec.mode == "minor" else (
        (0, 1, 2, 4, 5) if style.rhythm == "chinese" else tuple(range(7))
    )
    scale_pitches = [n for n in range(lo, hi + 1) if (n - root) % 12 in [scale[d] for d in allowed_degrees]]
    if not scale_pitches:
        raise ValueError("指定调式在该音域内没有可用音符，请更换调性")
    comfortable = [n for n in scale_pitches if comfort_lo <= n <= comfort_hi] or scale_pitches
    center = sum(comfortable) / len(comfortable)
    neutral = fit["brightness"] is None or .35 <= fit["brightness"] <= .60
    harmony_shift = 0 if neutral else (-12 if fit["brightness"] > .60 else 12)
    accompaniment_velocity = 0 if neutral else -7
    names = (("主旋律", plan.lead or style.lead), ("和声", style.harmony), ("吉他", style.guitar),
             ("贝斯", "synth_bass" if style.rhythm == "dance" else "bass"), ("鼓组", "drums"))
    if marching:
        names = (("主旋律", plan.lead or "horn"), ("弦乐和声", "strings"), ("小号应答", "trumpet"),
                 ("大号低音", "tuba"), ("战鼓与军鼓", "drums"))
    tracks = [Track(track_id=f"T{i}", name=name, instrument=instrument)
              for i, (name, instrument) in enumerate(names, 1)]
    melody, harmony, guitar, bass, drums = tracks
    timeline = []
    cursor = 0
    previous = min(comfortable, key=lambda n: abs(n - center))
    previous_voicing = None
    dynamic = {"gentle": -5, "melancholy": -7, "uplifting": 4, "bold": 8}[plan.mood]
    drum_energy = {"soft": -15, "medium": 0, "strong": 9}[plan.energy]
    motif = plan.motif
    verse_phrases = plan.verse_phrases or [motif, [0, motif[2], motif[1], -1],
                                           [0, motif[1], motif[3], motif[2]], [0, -1, -2, 0]]
    chorus_phrases = plan.chorus_phrases or [motif, [0, motif[1] + 1, motif[2], 0],
                                             motif, [1, 0, -1, 0]]

    def put(track, at, length, pitch, velocity, chord=None, loose=True):
        tick = max(cursor * beats * PPQ, round((cursor * beats + at) * PPQ)
                   + (rng.randint(-5, 5) if loose else 0))
        length = min(length, (cursor + 1) * beats - tick / PPQ)
        track.notes.append(Note(note_id=f"{track.track_id}-{len(track.notes)+1}", start_tick=tick,
                                duration_tick=max(1, round(length * PPQ)), pitch=pitch,
                                velocity=max(1, min(127, velocity)), chord=chord))

    for section, bars in MARCH_SECTIONS if marching else SECTIONS:
        timeline.append({"name": section, "start_bar": cursor, "bars": bars})
        for bar in range(bars):
            is_chorus = section == "副歌"
            closing = section == "尾奏" and bar == bars - 1
            intro = section == "前奏"
            if closing:
                degree = 0
            elif section == "过渡" or section == "尾奏":
                degree = (3, 4)[bar] if section == "过渡" else 4
            else:
                progression = plan.chorus if is_chorus else plan.verse
                degree = progression[bar % 4] - 1
            members = [scale[(degree + offset) % 7] + (12 if degree + offset >= 7 else 0)
                       for offset in (0, 2, 4, 6, 8)[:3 if marching or style.rhythm in ("rock", "folk", "dance", "cinematic") else 5]]
            # Resolve the dominant in minor with its raised third.
            if degree == 4 and spec.mode == "minor":
                members[1] += 1
            pcs = [(root + note) % 12 for note in members]
            third, fifth_interval = (pcs[1] - pcs[0]) % 12, (pcs[2] - pcs[0]) % 12
            chord = KEYS[pcs[0]] + ("m" if third == 3 else "")
            if len(pcs) > 3:
                chord += "maj9" if (pcs[3] - pcs[0]) % 12 == 11 else ("9♭5" if fifth_interval == 6 else "9")
            elif fifth_interval == 6:
                chord = KEYS[pcs[0]] + "dim"
            if style.rhythm == "rock":
                pcs[1:2] = []
                chord = KEYS[pcs[0]] + "5"
            section_gain = (10 if is_chorus else -8 if intro else 0) + dynamic
            guitar_pitches = [48 + pc for pc in pcs[:3]]
            guitar_pitches = sorted(guitar_pitches) + [60 + pcs[0]]
            backing_hits = (0, 2, 3.5) if marching and (intro or is_chorus) else (() if marching else guitar_times)
            for i, beat in enumerate((0,) if closing else backing_hits):
                if marching:
                    pitches = [n + 12 for n in guitar_pitches[1:3]] if is_chorus else [guitar_pitches[-1] + 7]
                    for note in pitches:
                        put(guitar, beat, .40 if not closing else 2.8, note, 91 + section_gain, loose=False)
                elif style.rhythm in ("folk", "pop", "chinese", "cinematic") and not closing and not (is_chorus and style.rhythm == "pop"):
                    put(guitar, beat, .46 if i else .85, guitar_pitches[(0, 2, 1, 3, 2, 1)[i]], 67 + section_gain)
                else:
                    for j, note in enumerate(guitar_pitches):
                        put(guitar, beat + .018 * j, beats - .18 if closing else .31 if style.rhythm != "rock" else .4,
                            note, 68 + section_gain - j * 2)
            # Choose the closest inversion to the previous chord in the harmony register.
            anchor = (55 if style.rhythm == "rock" else 56) + harmony_shift
            inversions = []
            for rotation in range(len(pcs)):
                ordered = pcs[rotation:] + pcs[:rotation]
                voice = [anchor + (ordered[0] - anchor) % 12]
                for pitch_class in ordered[1:]:
                    voice.append(voice[-1] + (pitch_class - voice[-1]) % 12)
                inversions.append(voice)
            voicing = min(inversions, key=lambda v: sum(abs(n - p) for n, p in zip(v, previous_voicing or [anchor + i * 4 for i in range(len(v))])))
            previous_voicing = voicing
            if style.rhythm == "dance" and not closing:
                harmony_hits = tuple((beat + .2, .70) for beat in range(beats))
            else:
                harmony_hits = ((0, beats - .16),) if closing or intro else ((0, 1.4), (beats - 1.45, 1.30))
            for beat, length in harmony_hits:
                for j, note in enumerate(voicing):
                    put(harmony, beat + j * .018, length, note, 55 + section_gain + accompaniment_velocity, chord)
            base = 35 + (pcs[0] - 35) % 12
            fifth = base + (pcs[1 if style.rhythm == "rock" else 2] - base) % 12
            if fifth > 51:
                fifth -= 12
            for i, beat in enumerate((0,) if closing else bass_times):
                if intro and (bar == 0 or i > 0):
                    continue
                note = (base, fifth, base, base + 12, fifth, base)[i]
                put(bass, beat, beats - .45 if closing else (.55 if style.rhythm in ("soul", "lofi", "rock", "dance") else .82),
                    note, 75 + section_gain - i % 2 * 6)

            drum_hits = [(36, 0)] if closing else list(DRUMS[style.rhythm])
            if marching and not closing:
                if is_chorus and bar % 4 == 0:
                    drum_hits.append((49, 0))
                if (section == "过渡" and bar == bars - 1) or (is_chorus and bar % 4 == 3):
                    drum_hits.extend([(38, 3.25), (38, 3.5), (45, 3.75)])
            elif not (intro or closing):
                if style.rhythm == "dance":
                    drum_hits += [(46, beat + .5) for beat in range(beats)]
                elif style.rhythm not in ("cinematic", "chinese"):
                    hat = 70 if style.rhythm == "bossa" else 42
                    swing = .08 if style.rhythm in ("soul", "lofi", "rock") else 0
                    drum_hits += [(hat, i / 2 + (swing if i % 2 else 0)) for i in range(beats * 2)]
                if is_chorus and bar == 0:
                    drum_hits.append((49, 0))
                elif section == "过渡" and bar == bars - 1:
                    drum_hits.extend([(45, beats - .5), (47, beats - .25)])
            if marching or not (intro and bar == 0):
                for drum, beat in drum_hits:
                    put(drums, beat, .12, drum, (50 if drum in (42, 46, 70) else 87) + section_gain + drum_energy)

            if closing:
                tonic = [n for n in scale_pitches if n % 12 == root]
                put(melody, 0, beats - .31, min(tonic or comfortable, key=lambda n: abs(n - center)), 82, loose=False)
            elif not (intro and bar == 0):
                phrase = (chorus_phrases if is_chorus else verse_phrases)[bar % 4]
                target_center = center + (min(5, max(0, hi - center)) * .7 if is_chorus else 0)
                usable = scale_pitches if is_chorus else comfortable
                chord_tones = [note for note in usable if note % 12 in pcs]
                phrase_anchor = min(chord_tones or usable, key=lambda n: abs(n - target_center) + .25 * abs(n - previous))
                index = scale_pitches.index(phrase_anchor)
                lengthened = bar % 2 == 1
                starts = melody_times[:3] if lengthened else melody_times
                for i, beat in enumerate(starts):
                    step = phrase[i]
                    if bar == 3 and section in ("主歌", "副歌") and i == len(starts) - 1:
                        step = 0
                    note = scale_pitches[max(0, min(len(scale_pitches) - 1, index + step))]
                    if not is_chorus:
                        note = min(usable, key=lambda n: abs(n-note))
                    next_beat = starts[i + 1] if i + 1 < len(starts) else beats
                    factor = .91 if lengthened else .78
                    put(melody, beat, (next_beat - beat) * factor, note, 83 + section_gain + (5 if i == 0 else 0))
                    previous = note
            cursor += 1

    score = ScoreIR(project_id=spec.project_id, ppq=PPQ, tempo_map=[{"tick": 0, "bpm": spec.tempo}],
                    meter_map=[{"tick": 0, "meter": spec.meter}], tracks=tracks)
    assert all(lo <= n.pitch <= hi for n in melody.notes)
    fit["melody_range_midi"] = [min(n.pitch for n in melody.notes), max(n.pitch for n in melody.notes)]
    return score, {"style": style.label, "sections": timeline, "voice_fit": fit,
                   "harmony": [next(n.chord for n in harmony.notes if n.start_tick // (beats * PPQ) == bar)
                               for bar in range(cursor)]}

