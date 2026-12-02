"""曲风推荐：只用真实测量到的声音特征，输出可解释的规则适配结果。

明确区分：
- rule_fit_score：规则适配分（0–1），不是歌曲匹配概率；
- statistical_accuracy：本模块不产出统计准确率，一律 None。
未测量字段不参与打分，也不输出默认值。
"""
from __future__ import annotations

from .pitch import midi_to_name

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
SOURCE_LABEL = {
    "manual_assessment": "人工自评（用户自报，非声学检测）",
    "uploaded_audio": "上传音频分析",
    "live_pitch_test": "实时音高检测",
}


def _num(value):
    try:
        if value is None:
            return None
        f = float(value)
        return f if f == f and abs(f) != float("inf") else None
    except (TypeError, ValueError):
        return None


def _comfort(features: dict, lo: float, hi: float) -> dict:
    cr = features.get("comfortable_range")
    if isinstance(cr, dict) and _num(cr.get("min_midi")) is not None \
            and _num(cr.get("max_midi")) is not None:
        return {"min_midi": _num(cr["min_midi"]), "max_midi": _num(cr["max_midi"]),
                "min_note": cr.get("min_note") or midi_to_name(_num(cr["min_midi"])),
                "max_note": cr.get("max_note") or midi_to_name(_num(cr["max_midi"])),
                "basis": "measured" if features.get("measurement_source") != "manual_assessment"
                else "self_reported"}
    mid = _num(features.get("median_midi"))
    if mid is None:
        mid = (lo + hi) / 2
    c_lo, c_hi = max(lo, mid - 2), min(hi, mid + 2)
    return {"min_midi": round(c_lo, 2), "max_midi": round(c_hi, 2),
            "min_note": midi_to_name(c_lo), "max_note": midi_to_name(c_hi),
            "basis": "range_center_estimate"}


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
        "confidence": None,
    }


def recommend(features: dict, topic: str = "其他", limit: int = 3,
              profile_meta: dict | None = None) -> dict:
    features = features or {}
    lo = _num(features.get("min_midi"))
    hi = _num(features.get("max_midi"))
    if lo is None or hi is None or hi <= lo:
        raise ValueError("声音画像缺少有效音域，无法推荐")
    span = hi - lo
    brightness = _num(features.get("brightness"))
    pitch_dev = features.get("pitch_deviation")
    deviation = _num(pitch_dev.get("mean_cents")) if isinstance(pitch_dev, dict) else None
    stability = _num(features.get("target_stability"))
    source = features.get("measurement_source") or "unknown"

    results = []
    for style, base in TOPIC_STYLES.get(topic, [("抒情流行", .7), ("民谣", .65)]):
        bpm, mood, desc = STYLE_META.get(style, (88, "中性", ""))
        score = base
        reasons = [f"题材「{topic}」与该曲风的规则匹配度 {base:.2f}"]
        if span >= 20 and style in ("史诗交响", "合唱", "摇滚"):
            score += .08
            reasons.append("音域跨度 ≥ 20 半音，可承载大跳与副歌爆发")
        if span < 14 and style in ("民谣", "抒情流行"):
            score += .06
            reasons.append("音域跨度较窄，旋律以级进为主更合适")
        if brightness is not None and brightness > .6 and style in ("轻流行", "流行", "合唱"):
            score += .05
            reasons.append(f"实测明亮度 {brightness:.2f} 偏高，适合偏亮的编制")
        if brightness is not None and brightness < .35 and style in ("民谣", "古典叙事", "新世纪"):
            score += .04
            reasons.append(f"实测明亮度 {brightness:.2f} 偏低，适合温暖/暗色编制")
        if deviation is not None and deviation > 45 and style in ("抒情流行", "史诗交响"):
            score -= .05
            reasons.append(f"实测段内音准偏差 {deviation:.0f} 音分，暂不建议长音密集的曲风")
        if stability is not None and stability < .7 and style in ("R&B", "爵士"):
            score -= .04
            reasons.append(f"实测目标音准稳定性 {stability:.2f}，转音密集的曲风难度偏高")
        results.append({
            "style": style, "bpm": bpm, "mood": mood, "description": desc,
            "rule_fit_score": round(max(0.0, min(1.0, score)), 2),
            "score_kind": "rule_fit",
            "basis": reasons,
        })
    results.sort(key=lambda x: x["rule_fit_score"], reverse=True)
    results = results[:limit]
    for r in results:
        r["rank_basis"] = "按规则适配分排序，非统计概率"

    key = choose_key(lo, hi, topic, results[0]["mood"] if results else "")
    advice = []
    if span >= 24:
        advice.append("音域跨度大，副歌可安排高音，但不要连续挑战极限")
    elif span >= 16:
        advice.append("音域适中，适合叙事性旋律推进")
    else:
        advice.append("音域较窄，建议旋律以级进为主")
    if source == "manual_assessment":
        advice.append("当前音域来自人工自评，音色与音准仍需上传清唱或完成智能检测后才能评估")
    if deviation is not None and deviation > 45:
        advice.append("段内音准波动偏大，避免长音保持")
    advice.append(f"题材「{topic}」建议主歌收敛、副歌释放")

    comfort = _comfort(features, lo, hi)
    rule_score = results[0]["rule_fit_score"] if results else 0.0
    handoff = None
    if profile_meta and profile_meta.get("id"):
        handoff = {
            "voice_profile_id": profile_meta["id"],
            "profile_version": profile_meta.get("profile_version") or "1.0",
            "measurement_source": source,
            "topic": topic,
            "recommended_style": results[0]["style"] if results else "",
            "bpm": results[0]["bpm"] if results else 88,
            "key": key["key"],
            "mode": key["mode"],
            "min_midi": lo,
            "max_midi": hi,
            "comfortable_range": {"min_midi": comfort["min_midi"], "max_midi": comfort["max_midi"],
                                  "min_note": comfort["min_note"], "max_note": comfort["max_note"]},
            "rule_score": rule_score,
            "basis": results[0]["basis"] if results else [],
        }

    return {
        "voice_summary": {
            "voice_type": features.get("register_descriptor") or features.get("voice_type"),
            "range": f"{midi_to_name(lo)} - {midi_to_name(hi)}",
            "span_semitones": round(span, 1),
            "comfortable_range": comfort,
            "brightness": brightness,
            "pitch_deviation_cents": deviation,
            "target_stability": stability,
            "measurement_source": source,
            "source_label": SOURCE_LABEL.get(source, "未知来源"),
        },
        "recommendations": results,
        "key_suggestion": key,
        "advice": "；".join(advice) + "。",
        "rule_fit_disclaimer": "rule_fit_score 是规则适配分，不是歌曲匹配概率；本阶段不产出统计准确率。",
        "statistical_accuracy": None,
        "handoff": handoff,
    }
