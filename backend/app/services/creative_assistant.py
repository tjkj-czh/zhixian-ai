"""Conversation replies and structured briefs for the Ziqi assistant."""
import json
import re

from pydantic import BaseModel, Field, field_validator

from ..core.config import settings
from ..gateways import llm_gateway
from ..gateways.llm_gateway import parse_object
from .arrangement import match_style

TOPICS = {
    "思乡": ("思乡", "乡愁", "故乡", "老家", "家乡", "归乡", "归途"),
    "爱情": ("爱情", "恋爱", "暗恋", "分手", "告白"),
    "励志": ("励志", "追梦", "梦想", "重新出发"),
    "风景": ("风景", "山海", "海边", "日落", "晨雾"),
    "赞美": ("赞美", "赞颂", "歌颂"),
    "战争": ("战争", "战地", "战火"),
    "人生": ("人生", "成长", "离别", "告别", "毕业", "友情", "亲情", "重逢"),
}
MOODS = {
    "温暖 · 怀念": ("温暖", "怀念", "怀旧", "温暖怀旧"),
    "深情 · 浪漫": ("深情", "浪漫", "甜蜜"),
    "悲壮 · 激昂": ("悲壮", "激昂", "热血"),
    "宁静 · 治愈": ("宁静", "治愈", "安静", "温柔", "轻柔"),
    "欢乐 · 轻快": ("欢乐", "轻快", "欢快", "明快"),
    "忧伤 · 内省": ("忧伤", "悲伤", "遗憾", "惆怅", "内省", "孤独"),
}
SYSTEM = """你是知弦的音乐创作顾问子期。用中文给一到三条具体音乐建议，并输出单个 JSON 对象。
键 reply 是给用户的完整答复。键 brief 是对象，包含四个字符串 topic（故事题材）、mood（情绪）、
style（曲风）、clues（故事线索和乐器要求）。没有音乐创作方向时 brief 填 null。
保留已有情节与乐器要求，按最新要求调整。topic 最多 40 字，mood 和 style 各最多 64 字，clues 最多 500 字。"""


class CreativeBrief(BaseModel):
    topic: str = Field(min_length=1, max_length=40)
    mood: str = Field(min_length=1, max_length=64)
    style: str = Field(min_length=1, max_length=64)
    clues: str = Field(min_length=1, max_length=500)

    @field_validator("topic", "mood", "style", "clues", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


class AssistantReply(BaseModel):
    reply: str = Field(min_length=1, max_length=2400)
    brief: CreativeBrief | None = None

    @field_validator("reply", mode="before")
    @classmethod
    def trim_reply(cls, value):
        return value.strip() if isinstance(value, str) else value


def last_result(messages: list[dict]) -> tuple[str | None, dict | None]:
    # Older conversations stored role and content only.
    last_turn = next((turn for turn in reversed(messages) if turn.get("role") == "assistant"), {})
    return last_turn.get("engine"), last_turn.get("brief")


def _cue(cues: dict[str, tuple[str, ...]], message: str) -> str | None:
    for label, words in cues.items():
        if any(word in message for word in words):
            return label
    return None


def _fallback(message: str, previous: dict | None) -> AssistantReply:
    topic = _cue(TOPICS, message)
    mood = _cue(MOODS, message)
    style = match_style(message)
    style_name = style.label if style else "爵士" if "爵士" in message else None
    followup = any(word in message for word in ("改成", "换成", "保留", "加入", "加一", "副歌", "主歌", "鼓", "钢琴"))
    has_direction = bool(topic or mood or style_name or followup or
                         re.search(r"(写|作|做|谱|创作|想要|想听|想写|讲述).{0,14}(首|歌|音乐|曲|故事)", message))
    if not has_direction and previous:
        has_direction = len(message) >= 8 and not message.endswith(("？", "?"))
    if not has_direction:
        return AssistantReply(reply=("这个方向可以继续细化。你想先调整情绪、配器，还是补一个具体的故事画面？"
                                     if previous else "你想写谁的故事？给我一个画面、想表达的情绪，或喜欢的曲风就可以开始。"),
                              brief=CreativeBrief.model_validate(previous) if previous else None)

    old = previous or {}
    clues = message[:500]
    earlier = old.get("clues", "")
    if earlier and message not in earlier:
        latest = message[:240]
        clues = earlier[:500 - len(latest) - 3].rstrip("；。 ") + "；" + latest
    elif earlier:
        clues = earlier
    brief = CreativeBrief(
        topic=topic or old.get("topic", "自定义"),
        mood=mood or old.get("mood", "按提示词"),
        style=style_name or old.get("style", "自动匹配"),
        clues=clues,
    )
    ideas = {
        "原声民谣": "可让木吉他在主歌留下呼吸，副歌抬高旋律并加入贝斯。",
        "国风融合": "可让笛子陈述主题，拨弦回答旋律，副歌再打开和声。",
        "蓝调摇滚": "可用一个短小的电吉他动机贯穿主歌，副歌用鼓和贝斯把重拍推出来。",
        "巴萨诺瓦": "可用尼龙吉他的切分和弦托住旋律，贝斯强调第一、第三拍。",
        "新灵魂 R&B": "可用电钢和带切分的贝斯制造松弛感，让主旋律留出空拍。",
        "电子舞曲": "可先留出稀疏的前奏，副歌让四拍底鼓和合成器动机同时进入。",
    }
    advice = ideas.get(brief.style, "可先用主歌交代一个具体画面，再让副歌重复最想留下的那一句。")
    return AssistantReply(reply=f"我已整理成「{brief.topic}」方向的创作简报。{advice}",
                          brief=brief)


def respond(messages: list[dict], previous: dict | None) -> tuple[AssistantReply, str]:
    fallback = _fallback(messages[-1]["content"], previous)
    if llm_gateway.available():
        system = SYSTEM
        if previous:
            system += "\n上轮确认的创作简报：" + json.dumps(previous, ensure_ascii=False)
        history = [{"role": item["role"], "content": item["content"][-900:]}
                   for item in messages[-11:-1] if item.get("role") in ("user", "assistant")]
        history.append({"role": "user", "content": messages[-1]["content"]})
        try:
            raw = llm_gateway.chat([{"role": "system", "content": system}, *history],
                                    capability="chat", temperature=.3, max_tokens=480,
                                    timeout=min(settings.LLM_TIMEOUT, 20), retries=0, json_object=True)
            parsed = AssistantReply.model_validate(parse_object(raw))
            if parsed.reply in {"回复", "自然语言", "给用户看的自然语言", "完整答复"}:
                return fallback, "template"
            if parsed.brief is not None and fallback.brief is not None:
                message = messages[-1]["content"]
                topic = _cue(TOPICS, message)
                mood = _cue(MOODS, message)
                style = match_style(message)
                parsed.brief.topic = topic or (previous or {}).get("topic") or parsed.brief.topic
                if mood:
                    parsed.brief.mood = mood
                if style:
                    parsed.brief.style = style.label
            elif parsed.brief is None:
                parsed.brief = fallback.brief
            return parsed, "llm"
        except (RuntimeError, TypeError, AttributeError, ValueError):
            pass
    return fallback, "template"

