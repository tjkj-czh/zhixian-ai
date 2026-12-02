"""歌词生成服务：DeepSeek/OpenAI 兼容 API，失败自动降级为内置模板引擎。"""
import json
import re
import random
import requests
from flask import current_app

STRUCTURE_HINT = """请严格返回 JSON（不要 markdown 代码块），格式如下：
{
  "title": "歌名",
  "style": "曲风",
  "mood": "情绪",
  "bpm": 88,
  "sections": [
    {"type": "主歌1", "lines": ["第一句", "第二句", "第三句", "第四句"]},
    {"type": "预副歌", "lines": ["...", "..."]},
    {"type": "副歌", "lines": ["...", "...", "...", "..."]},
    {"type": "主歌2", "lines": ["...", "...", "...", "..."]},
    {"type": "副歌", "lines": ["...", "...", "...", "..."]},
    {"type": "桥段", "lines": ["...", "..."]},
    {"type": "副歌", "lines": ["...", "...", "...", "..."]}
  ]
}"""

SYSTEM_PROMPT = """你是一位对华语流行音乐有深刻理解的资深词人。你擅长根据用户提供的题材、线索与声线特质创作原创歌词。
要求：
1. 歌词必须有画面感、押韵自然、有情绪递进，主歌叙事、副歌抒情抓人。
2. 每一段 4 行左右，每行 8-16 字，不要出现说教和口号。
3. 只输出 JSON，不要解释，不要使用 markdown 代码块。
4. 主题必须紧扣用户给的题材与线索，不得跑题。"""


def _extract_json(text: str):
    """从可能含 markdown / 前后缀的文本中提取 JSON。"""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.I)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("响应中未找到 JSON 对象")
    candidate = text[start:end + 1]
    # 修复常见的尾随逗号
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    return json.loads(candidate)


def _normalize(data: dict, topic: str, clues: str, style: str, bpm: int) -> dict:
    sections = data.get("sections") or []
    clean = []
    for s in sections:
        if not isinstance(s, dict):
            continue
        lines = [str(x).strip() for x in (s.get("lines") or []) if str(x).strip()]
        if lines:
            clean.append({"type": str(s.get("type") or "段落").strip(), "lines": lines})
    if len(clean) < 3:
        raise ValueError("歌词段落不足")
    return {
        "title": str(data.get("title") or "未命名作品").strip()[:60],
        "topic": topic,
        "clues": clues,
        "style": str(data.get("style") or style).strip(),
        "mood": str(data.get("mood") or "").strip(),
        "bpm": int(data.get("bpm") or bpm),
        "sections": clean,
    }


def call_llm(messages: list) -> str:
    cfg = current_app.config
    api_key = cfg.get("LLM_API_KEY", "")
    base_url = cfg.get("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
    model = cfg.get("LLM_MODEL", "deepseek-chat")
    if not api_key:
        raise RuntimeError("NO_API_KEY")
    resp = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": model, "messages": messages, "temperature": 0.85, "max_tokens": 2048},
        timeout=cfg.get("LLM_TIMEOUT", 60),
    )
    resp.raise_for_status()
    payload = resp.json()
    return payload["choices"][0]["message"]["content"]


# ---------------- 内置降级引擎 ----------------

THEME_IMAGES = {
    "战争": {
        "objects": ["旗", "烽火", "战壕", "炮火", "钢盔", "家书", "号角", "硝烟", "城墙", "枪声", "黎明", "伤痕"],
        "feel": ["滚烫", "沉重", "嘶哑", "无声", "惊醒"],
        "title": ["烽火何时熄", "旗在风中", "最后的家书", "黎明之前", "山河无言"],
    },
    "风景": {
        "objects": ["远山", "溪流", "云影", "麦田", "晨雾", "晚霞", "海风", "白鹭", "野花", "星空", "薄雪", "炊烟"],
        "feel": ["安静", "辽阔", "温柔", "明亮", "清澈"],
        "title": ["远山之外", "风过麦田", "云影流转", "晚霞漫过", "有风经过的地方"],
    },
    "爱情": {
        "objects": ["街灯", "雨伞", "信笺", "旧照片", "晚风", "咖啡", "车站", "掌心", "月光", "誓言", "背影", "花期"],
        "feel": ["温热", "忐忑", "绵长", "眷恋", "微醺"],
        "title": ["晚风说爱你", "你的名字", "雨后的街", "掌心温度", "慢慢喜欢你"],
    },
    "悲壮": {
        "objects": ["残阳", "断碑", "长夜", "冷雨", "旧梦", "归途", "热血", "背影", "孤城", "最后一程", "风雪", "诀别"],
        "feel": ["苍凉", "滚烫", "沉默", "决绝", "悲凉"],
        "title": ["残阳如血", "一去不回", "长夜将尽", "最后的告别", "风雪归途"],
    },
    "思乡": {
        "objects": ["老屋", "炊烟", "站台", "月光", "稻田", "旧信", "河道", "门槛", "故乡的云", "童年", "归雁", "灯火"],
        "feel": ["柔软", "酸涩", "遥远", "清晰", "温热"],
        "title": ["月亮照着故乡", "回不去的夏天", "站台以北", "炊烟升起", "远方有多远"],
    },
    "赞美": {
        "objects": ["晨光", "山河", "微风", "星辰", "花开", "清泉", "大地", "天空", "颂歌", "灯火", "希望", "拥抱"],
        "feel": ["明亮", "开阔", "温暖", "庄严", "轻盈"],
        "title": ["光的赞歌", "山河颂", "多么美好", "心向晴朗", "赞美这一刻"],
    },
}

DEFAULT_IMAGES = THEME_IMAGES["风景"]


def _pick_clue_words(clues: str):
    """从用户线索中抽取关键词，用于把歌词钉在具体意象上。"""
    if not clues:
        return []
    words = re.split(r"[,，。;；\s、/|]+", clues.strip())
    return [w for w in words if 1 <= len(w) <= 8][:8]


def _build_line(obj: str, feel: str, index: int) -> str:
    templates = [
        f"{obj}里藏着一种{feel}",
        f"谁把{obj}写成了{feel}的诗",
        f"我沿着{obj}慢慢走过去",
        f"{obj}不说话 却什么都说起",
        f"那一夜{obj}把梦都照亮",
        f"风吹过{obj} 也吹过我和你",
        f"当{obj}再次出现在眼底",
        f"把{feel}留给{obj}做结局",
    ]
    return templates[index % len(templates)]


def fallback_generate(topic: str, clues: str, style: str, bpm: int, voice_info: dict = None) -> dict:
    """离线模板引擎：根据题材/线索生成结构完整的原创歌词。"""
    imgs = THEME_IMAGES.get(topic, DEFAULT_IMAGES)
    clue_words = _pick_clue_words(clues)
    pool = list(imgs["objects"]) + clue_words
    random.shuffle(pool)
    if len(pool) < 8:
        pool += list(DEFAULT_IMAGES["objects"])
    feels = imgs["feel"]

    def block(count=4, offset=0):
        return [_build_line(pool[(offset + i) % len(pool)], feels[i % len(feels)], offset + i)
                for i in range(count)]

    sections = [
        {"type": "主歌1", "lines": block(4, 0)},
        {"type": "预副歌", "lines": block(2, 4)},
        {"type": "副歌", "lines": block(4, 6)},
        {"type": "主歌2", "lines": block(4, 10)},
        {"type": "副歌", "lines": block(4, 6)},
        {"type": "桥段", "lines": block(2, 14)},
        {"type": "副歌", "lines": block(4, 6)},
    ]
    title = imgs["title"][random.randrange(len(imgs["title"]))]
    if clue_words:
        title = clue_words[0] if len(clue_words[0]) <= 8 else title
    return {
        "title": title,
        "topic": topic,
        "clues": clues,
        "style": style or "抒情流行",
        "mood": imgs["feel"][0],
        "bpm": bpm or 88,
        "sections": sections,
        "_fallback": True,
    }


def generate_lyrics(topic: str, clues: str, style: str = "抒情流行", bpm: int = 88,
                    voice_info: dict = None, key: str = "C") -> tuple:
    """生成歌词，返回 (lyrics_dict, engine_name)。优先 LLM，失败降级。"""
    voice_desc = ""
    if voice_info:
        voice_desc = (f"演唱者声线：{voice_info.get('voice_type', '未知')}，"
                      f"舒适音域 {voice_info.get('min_note', '')} - {voice_info.get('max_note', '')}，"
                      f"建议调性 {key}。")
    user_prompt = (
        f"题材：{topic}\n"
        f"创作线索：{clues or '无特别线索，请自由发挥'}\n"
        f"指定曲风：{style}\n"
        f"建议速度：{bpm} BPM\n"
        f"{voice_desc}\n"
        f"{STRUCTURE_HINT}"
    )
    try:
        text = call_llm([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])
        data = _extract_json(text)
        return _normalize(data, topic, clues, style, bpm), "llm"
    except Exception as exc:  # noqa: BLE001 - 任何异常都降级，保证流程可用
        current_app.logger.warning("LLM 生成失败，降级模板引擎: %s", exc)
        return fallback_generate(topic, clues, style, bpm, voice_info), "template"


def revise_lyrics(lyrics: dict, instruction: str) -> tuple:
    """按用户指令修改歌词，返回 (new_lyrics, engine_name)。"""
    current_json = json.dumps(lyrics.get("sections", []), ensure_ascii=False)
    prompt = (
        f"以下是现有歌词段落：\n{current_json}\n\n"
        f"用户修改要求：{instruction}\n\n"
        f"请在保留原主题和整体结构的前提下修改，返回完整的新 JSON（不要 markdown 代码块）：\n"
        f'{{"title": "...", "style": "...", "mood": "...", "bpm": 88, "sections": [{{"type": "副歌", "lines": ["..."]}}]}}'
    )
    try:
        text = call_llm([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ])
        data = _extract_json(text)
        merged = dict(lyrics)
        merged["sections"] = _normalize(data, lyrics.get("topic", ""), lyrics.get("clues", ""),
                                        lyrics.get("style", ""), lyrics.get("bpm", 88))["sections"]
        for k in ("title", "style", "mood", "bpm"):
            if k in data and data[k]:
                merged[k] = data[k]
        return merged, "llm"
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning("LLM 修改失败，使用本地规则修改: %s", exc)
        return _local_revise(lyrics, instruction), "template"


def _local_revise(lyrics: dict, instruction: str) -> dict:
    """离线修改：识别段落/关键词，做替换与情绪加强。"""
    import copy
    out = copy.deepcopy(lyrics)
    sections = out.get("sections", [])
    target = None
    for kw in ("副歌", "主歌", "桥段", "预副歌"):
        if kw in instruction:
            target = kw
            break
    words = _pick_clue_words(instruction)
    changed = 0
    for sec in sections:
        if target and target not in sec.get("type", ""):
            continue
        for i, line in enumerate(sec.get("lines", [])):
            if changed >= 3:
                break
            new_line = line
            for w in words:
                if w not in new_line:
                    new_line = re.sub(r"[，。！？,.]?$", "", new_line) + f"，{w}"
                    break
            if new_line != line:
                sec["lines"][i] = new_line
                changed += 1
            elif "激" in instruction or "强烈" in instruction or "高昂" in instruction:
                sec["lines"][i] = line.replace("。", "！").replace("，", "——")
                changed += 1
            elif "温柔" in instruction or "柔和" in instruction or "安静" in instruction:
                sec["lines"][i] = line.replace("！", "。").replace("——", "，")
                changed += 1
    if "改" in instruction and changed == 0 and sections:
        sec = sections[min(2, len(sections) - 1)]
        if sec["lines"]:
            sec["lines"][-1] = sec["lines"][-1].rstrip("。！") + "，一切都还来得及。"
    out["_revised"] = True
    return out
