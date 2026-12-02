"""曲风推荐：基于声音画像 + 题材，输出适合的曲风/调性/建议。"""
from __future__ import annotations
from .audio_analysis import midi_to_name

TOPIC_STYLES = {
    "战争": [("史诗交响", .9), ("摇滚", .75), ("民谣叙事", .6)],
    "风景": [("民谣", .9), ("轻流行", .8), ("新世纪", .7)],
    "爱情": [("抒情流行", .95), ("R&B", .75), ("爵士", .6)],
    "悲壮": [("史诗交响", .85), ("古典叙事", .8), ("摇滚", .65)],
    "思乡": [("民谣", .95), ("抒情流行", .75), ("古风", .7)],
    "赞美": [("赞美诗", .95), ("流行", .75), ("合唱", .7)],
}
STYLE_META = {
    "抒情流行": (82, "温柔真挚", "旋律清晰，突出人声情感"),
    "民谣": (88, "质朴叙事", "木吉他质感，适合讲故事"),
    "轻流行": (104, "清新明亮", "轻快编制，干净律动"),
    "摇滚": (125, "力量激昂", "强节奏电声，适合宣泄"),
    "史诗交响": (80, "恢弘庄重", "大编制铺陈，宏大叙事"),
    "R&B": (90, "慵懒深情", "切分律动，和声丰富"),
    "爵士": (110, "慵懒优雅", "七九和弦，摇摆律动"),
    "古风": (76, "典雅悠远", "五声音阶，意境留白"),
    "赞美诗": (80, "温暖崇高", "和声丰满，气息绵长"),
    "合唱": (86, "明亮团结", "多声部，集体表达"),
    "古典叙事": (82, "深沉内敛", "钢琴弦乐，戏剧张力"),
    "新世纪": (82, "空灵宁静", "氛围铺底，音场开阔"),
    "流行": (104, "积极明快", "标准流行编制，朗朗上口"),
    "民谣叙事": (84, "沉稳讲述", "叙事性强，适合史诗题材"),
}


def choose_key(lo: float, hi: float, topic: str = "", mood: str = "") -> dict:
    center = (lo + hi) / 2
    shift = max(-12, min(12, int(round(67 - center))))
    minor = topic in ("战争", "悲壮", "思乡") or any(k in (mood or "") for k in ("悲", "壮", "忧", "沉"))
    idx = shift % 12
    minor_roots = ["A", "A#", "B", "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#"]
    major_roots = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    return {
        "key": (minor_roots if minor else major_roots)[idx],
        "mode": "minor" if minor else "major",
        "comfortable_range": f"{midi_to_name(lo)} - {midi_to_name(hi)}",
    }


def recommend(features: dict, topic: str = "其他", limit: int = 3) -> dict:
    lo = float(features.get("min_midi", 60))
    hi = float(features.get("max_midi", 72))
    brightness = float(features.get("brightness", .5))
    warmth = float(features.get("warmth", .5))
    stability = float(features.get("stability", .7))
    span = hi - lo

    results = []
    for style, base in TOPIC_STYLES.get(topic, [("抒情流行", .7), ("民谣", .65)]):
        bpm, mood, desc = STYLE_META.get(style, (88, "中性", ""))
        score = base
        if span >= 20 and style in ("史诗交响", "合唱", "摇滚"):
            score += .08
        if span < 14 and style in ("民谣", "抒情流行"):
            score += .06
        if brightness > .6 and style in ("轻流行", "流行", "合唱"):
            score += .05
        if warmth > .6 and style in ("民谣", "抒情流行", "爵士"):
            score += .05
        results.append({"style": style, "score": round(min(.99, score), 2),
                        "bpm": bpm, "mood": mood, "description": desc})
    results.sort(key=lambda x: x["score"], reverse=True)
    results = results[:limit]

    key = choose_key(lo, hi, topic, results[0]["mood"] if results else "")
    advice_parts = []
    if span >= 24:
        advice_parts.append("音域宽广，副歌可设计高音爆发点")
    elif span >= 16:
        advice_parts.append("音域适中，适合叙事性旋律推进")
    else:
        advice_parts.append("音域较窄，建议旋律以级进为主")
    if stability < .55:
        advice_parts.append("音准波动偏大，避免长音保持")
    advice_parts.append(f"题材「{topic}」建议主歌收敛、副歌释放")
    return {
        "voice_summary": {
            "voice_type": features.get("voice_type", "未知"),
            "range": f"{midi_to_name(lo)} - {midi_to_name(hi)}",
            "span_semitones": round(span, 1),
            "brightness": brightness, "warmth": warmth, "stability": stability,
            "confidence": features.get("confidence", .8),
        },
        "recommendations": results,
        "key_suggestion": key,
        "advice": "；".join(advice_parts) + "。",
        "catalog_note": "无可信曲谱时仅作风格推荐，不伪造匹配率（V2.0 R09）",
    }
