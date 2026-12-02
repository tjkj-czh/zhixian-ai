"""歌词服务：经 LLM Gateway 生成/修改结构化歌词，失败降级内置模板引擎。"""
from __future__ import annotations
import json
import re
import random

from ..gateways import llm_gateway

SYSTEM_PROMPT = """你是资深华语词人。根据用户题材与线索创作原创歌词，要求画面感、押韵自然、情绪递进（主歌叙事、副歌抓人）。
只输出 JSON，不要 markdown 代码块，格式：
{"title":"歌名","style":"曲风","mood":"情绪","bpm":88,"sections":[{"type":"主歌1","lines":["句1","句2","句3","句4"]},{"type":"副歌","lines":["...","...","...","..."]},{"type":"主歌2","lines":["..."]},{"type":"副歌","lines":["..."]},{"type":"桥段","lines":["...","..."]},{"type":"副歌","lines":["..."]}]}
每行 8-16 字，每段 4 行左右。"""


def _extract_json(text: str) -> dict:
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.I)
    if fence:
        text = fence.group(1).strip()
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        raise ValueError("无 JSON")
    return json.loads(re.sub(r",\s*([}\]])", r"\1", text[s:e + 1]))


def _normalize(data: dict, topic: str, clues: str, style: str, bpm: int) -> dict:
    sections = []
    for sec in data.get("sections", []):
        if not isinstance(sec, dict):
            continue
        lines = [str(x).strip() for x in (sec.get("lines") or []) if str(x).strip()]
        if lines:
            sections.append({"type": str(sec.get("type", "段落")), "lines": lines})
    if len(sections) < 3:
        raise ValueError("段落不足")
    return {
        "title": str(data.get("title", "未命名作品"))[:60],
        "topic": topic, "clues": clues,
        "style": str(data.get("style") or style),
        "mood": str(data.get("mood", "")),
        "bpm": int(data.get("bpm") or bpm),
        "sections": sections,
    }


IMAGES = {
    "战争": (["旗", "烽火", "战壕", "炮火", "家书", "号角", "硝烟", "黎明", "城墙", "伤痕"], ["滚烫", "沉重", "嘶哑", "无声"], ["烽火何时熄", "旗在风中", "最后的家书"]),
    "风景": (["远山", "溪流", "云影", "麦田", "晨雾", "晚霞", "海风", "白鹭", "星空", "炊烟"], ["安静", "辽阔", "温柔", "清澈"], ["远山之外", "风过麦田", "有风经过的地方"]),
    "爱情": (["街灯", "雨伞", "信笺", "旧照片", "晚风", "车站", "掌心", "月光", "花期"], ["温热", "忐忑", "绵长", "眷恋"], ["晚风说爱你", "你的名字", "掌心温度"]),
    "悲壮": (["残阳", "断碑", "长夜", "冷雨", "旧梦", "归途", "热血", "孤城", "风雪", "诀别"], ["苍凉", "滚烫", "沉默", "决绝"], ["残阳如血", "一去不回", "风雪归途"]),
    "思乡": (["老屋", "炊烟", "站台", "月光", "稻田", "旧信", "河道", "归雁", "童年", "灯火"], ["柔软", "酸涩", "遥远", "温热"], ["月亮照着故乡", "回不去的夏天", "炊烟升起"]),
    "赞美": (["晨光", "山河", "微风", "星辰", "花开", "清泉", "大地", "天空", "希望", "拥抱"], ["明亮", "开阔", "温暖", "庄严"], ["光的赞歌", "山河颂", "心向晴朗"]),
}


def _clue_words(clues: str) -> list[str]:
    if not clues:
        return []
    return [w for w in re.split(r"[,，。;；\s、/|]+", clues.strip()) if 1 <= len(w) <= 8][:8]


def generate(topic: str, clues: str, style: str = "抒情流行", bpm: int = 88,
             voice_info: dict | None = None, key: str = "C") -> tuple[dict, str]:
    """返回 (lyrics, engine)。优先 LLM，失败降级模板。"""
    voice_desc = ""
    if voice_info:
        voice_desc = (f"演唱者声线：{voice_info.get('voice_type','未知')}，"
                      f"舒适音域 {voice_info.get('min_note','')}-{voice_info.get('max_note','')}，调性 {key}。")
    user = f"题材：{topic}\n线索：{clues or '自由发挥'}\n曲风：{style}\n速度：{bpm}BPM\n{voice_desc}"
    try:
        text = llm_gateway.chat([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ], capability="json")
        return _normalize(_extract_json(text), topic, clues, style, bpm), "llm"
    except Exception:
        return _fallback(topic, clues, style, bpm), "template"


def revise(lyrics: dict, instruction: str) -> tuple[dict, str]:
    prompt = (f"现有歌词：{json.dumps(lyrics.get('sections', []), ensure_ascii=False)}\n"
              f"修改要求：{instruction}\n返回完整新 JSON，不要 markdown。")
    try:
        text = llm_gateway.chat([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ], capability="json")
        data = _extract_json(text)
        merged = dict(lyrics)
        merged["sections"] = _normalize(data, lyrics.get("topic", ""), lyrics.get("clues", ""),
                                        lyrics.get("style", ""), lyrics.get("bpm", 88))["sections"]
        for k in ("title", "style", "mood", "bpm"):
            if data.get(k):
                merged[k] = data[k]
        return merged, "llm"
    except Exception:
        import copy
        out = copy.deepcopy(lyrics)
        target = next((kw for kw in ("副歌", "主歌", "桥段", "预副歌") if kw in instruction), None)
        words = _clue_words(instruction)
        changed = 0
        for sec in out.get("sections", []):
            if target and target not in sec.get("type", ""):
                continue
            for i, line in enumerate(sec.get("lines", [])):
                if changed >= 3:
                    break
                new = line
                for w in words:
                    if w not in new:
                        new = re.sub(r"[，。！？,.]?$", "", new) + f"，{w}"
                        break
                if new != line:
                    sec["lines"][i] = new
                    changed += 1
                elif any(k in instruction for k in ("激", "强烈", "高昂")):
                    sec["lines"][i] = line.replace("。", "！").replace("，", "——")
                    changed += 1
        out["_revised"] = True
        return out, "template"


def _fallback(topic: str, clues: str, style: str, bpm: int) -> dict:
    objs, feels, titles = IMAGES.get(topic, IMAGES["风景"])
    pool = list(objs) + _clue_words(clues)
    random.shuffle(pool)
    while len(pool) < 8:
        pool += objs

    def block(n, off):
        return [f"{pool[(off+i)%len(pool)]}里藏着一种{feels[i%len(feels)]}" if i % 2 == 0
                else f"风吹过{pool[(off+i)%len(pool)]} 也吹过我和你" for i in range(n)]

    sections = [
        {"type": "主歌1", "lines": block(4, 0)},
        {"type": "副歌", "lines": block(4, 4)},
        {"type": "主歌2", "lines": block(4, 8)},
        {"type": "副歌", "lines": block(4, 4)},
        {"type": "桥段", "lines": block(2, 12)},
        {"type": "副歌", "lines": block(4, 4)},
    ]
    return {"title": titles[random.randrange(len(titles))], "topic": topic, "clues": clues,
            "style": style, "mood": feels[0], "bpm": bpm, "sections": sections}
