"""Structured songwriting with a drafting and editing pass through the LLM gateway."""
from __future__ import annotations
import json
import logging
import re
import random

from ..gateways import llm_gateway
from ..gateways.llm_gateway import parse_object
from ..schemas import SongSpec

log = logging.getLogger(__name__)

SECTION_ALIASES = {
    "主歌1": "主歌1", "verse": "主歌1", "verse 1": "主歌1", "verse 2": "主歌2",
    "主歌2": "主歌2", "预副歌": "预副歌", "pre-chorus": "预副歌", "pre chorus": "预副歌",
    "副歌": "副歌", "chorus": "副歌", "最终副歌": "最终副歌", "final chorus": "最终副歌",
    "bridge": "桥段", "桥段": "桥段", "叠句": "叠句", "refrain": "叠句",
    "尾声": "尾声", "outro": "尾声",
}
VOCAL_PROMPT = """为一首完整的原创歌曲写可唱歌词。沿用用户简报的语言、时代、场景和情绪。默认中文，用户要求英语时全曲用自然英语演唱。
根据制作方案选择结构与段落长度，避免固定段数或固定句数。保持故事视角连贯，让段落推进表达，而不是为了满足模板重复填句。非传统副歌作品可用叠句或主题发展形成辨识度。
开写前梳理一个可感知的场景、人物行动及变化。歌词应有具体细节和因果，不能编造用户未提供的个人经历。删掉换个题材也通用的口号、近义句和比喻堆砌。
适合副歌的作品应围绕一个短而自然的核心表达组织语言重音和重复。最终副歌可保留核心句，并根据故事结果作有意义的变化。避免强行为押韵改写自然语序。
每行一个便于演唱的短句，同段句长相近，为呼吸和长音留出空间。使用自然用词和清楚发音。不要把旋律音高或实际唱腔写成已经控制成功。
仅输出 JSON：{"title":"歌名","sections":[{"type":"段名","lines":["歌词"]}]}。每首歌包含 3 至 9 个段落，每段 1 至 10 行，总计 8 至 72 行。段名使用主歌1、主歌2、预副歌、副歌、最终副歌、桥段、叠句、尾声之一。
lines 只放要唱出的文字，每句一项。"""

EDIT_PROMPT = """你是负责歌曲定稿的词曲编辑。依据原始简报检查初稿并输出完整定稿 JSON。
逐段复述故事进展，检查歌词是否有具体行动、变化和自然情绪。逐句读出声音，修正难读的连续音节、空泛口号、重复意象和为押韵而倒装的表达。保留有效细节、叙述视角、核心表达和音乐风格。
保持初稿的段落顺序、段落类型和每段行数。若有副歌，保留副歌核心句，并让最终段落对故事发展作出回应。让同段句长相近，为呼吸和拖腔留出位置。
返回 {"title":"歌名","sections":[{"type":"段名","lines":["歌词"]]}。仅输出定稿，不输出评论、评分、舞台说明或音乐制作指令。"""


_REVISION_SCOPE = re.compile(r"(?:只|仅)(?:修改|改写|改|调整|润色|重写)\s*([^，。；;！？!]+)")
_DIRECT_REVISION_SCOPE = re.compile(
    r"(?:把|将)\s*((?:最终副歌|副歌|主歌\s*[一二12]?|预副歌|桥段|尾声)"
    r"(?:第[一二三四五六七八九十\d]+句|最后一句)?)"
    r"\s*(?:改|调整|润色|重写)"
)
_CHINESE_NUMBERS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
                    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _revision_scope(instruction: str, sections: list[dict]) -> dict[int, set[int] | None] | None:
    """Return explicitly editable section indexes and optional zero-based line indexes."""
    match = _REVISION_SCOPE.search(instruction) or _DIRECT_REVISION_SCOPE.search(instruction)
    if not match:
        return None
    target = match.group(1)
    selected_lines = {-1} if "最后一句" in target else set()
    line_numbers = re.findall(r"第([一二三四五六七八九十\d]+)句", target)
    for value in line_numbers:
        number = int(value) if value.isdigit() else _CHINESE_NUMBERS.get(value)
        if number:
            selected_lines.add(number - 1)

    selected = {}
    for index, section in enumerate(sections):
        name = str(section.get("type", ""))
        include = name in target
        if "最终副歌" in target:
            include = name == "最终副歌"
        elif "副歌" in target:
            include = name in ("副歌", "最终副歌")
        if "主歌" in target and name.startswith("主歌"):
            verse_names = re.findall(r"主歌\s*([12一二])", target)
            include = not verse_names or any(
                name == "主歌" + str(_CHINESE_NUMBERS.get(value, value)) for value in verse_names)
        if include:
            selected[index] = selected_lines or None
    return selected


EDIT_PROMPT += "\n用户明确要求只修改某些段落或句子时，只改指定范围，范围外的歌词必须原样保留。"


def _preserve_unrequested_sections(updated: list[dict], original: list[dict], instruction: str) -> list[dict]:
    scope = _revision_scope(instruction, original)
    if scope is None:
        return updated
    updated_by_occurrence = {}
    occurrence = {}
    for section in updated:
        name = section["type"]
        occurrence[name] = occurrence.get(name, 0) + 1
        updated_by_occurrence[(name, occurrence[name])] = section
    result = []
    occurrence = {}
    for index, old_section in enumerate(original):
        name = old_section["type"]
        occurrence[name] = occurrence.get(name, 0) + 1
        new_section = updated_by_occurrence.get((name, occurrence[name]))
        editable_lines = scope.get(index, set()) if index in scope else set()
        if index not in scope or new_section is None:
            result.append(old_section)
        elif editable_lines is None:
            lines = list(old_section["lines"])
            for line_index in range(min(len(lines), len(new_section["lines"]))):
                lines[line_index] = new_section["lines"][line_index]
            result.append({**old_section, "lines": lines})
        else:
            lines = list(old_section["lines"])
            for line_index in editable_lines:
                if line_index == -1:
                    line_index = len(lines) - 1
                if line_index < len(lines) and line_index < len(new_section["lines"]):
                    lines[line_index] = new_section["lines"][line_index]
            result.append({**old_section, "lines": lines})
    chorus_index = next((i for i, section in enumerate(result) if section["type"] == "副歌"), None)
    final_chorus_index = next((i for i in range(len(result) - 1, -1, -1)
                               if result[i]["type"] == "最终副歌"), None)
    if chorus_index is not None and final_chorus_index is not None:
        old_chorus = original[chorus_index]["lines"]
        new_chorus = result[chorus_index]["lines"]
        final_lines = result[final_chorus_index]["lines"]
        if new_chorus and final_lines and new_chorus[0] != final_lines[0]:
            if chorus_index in scope:
                result[final_chorus_index] = {**result[final_chorus_index],
                                              "lines": [new_chorus[0], *final_lines[1:]]}
            elif final_chorus_index in scope:
                result[chorus_index] = {**result[chorus_index],
                                        "lines": [final_lines[0], *new_chorus[1:]]}
        elif new_chorus and old_chorus and new_chorus[0] != old_chorus[0]:
            result[final_chorus_index] = {
                **result[final_chorus_index],
                "lines": [new_chorus[0], *final_lines[1:]],
            }
    return result


def _planned_structure(structure_plan) -> list[dict] | None:
    if not structure_plan:
        return None
    result = []
    for item in structure_plan:
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        if not isinstance(item, dict):
            raise ValueError("制作方案的歌词结构无效")
        section_type = SECTION_ALIASES.get(str(item.get("type", "")).strip().lower(),
                                           SECTION_ALIASES.get(str(item.get("type", "")).strip()))
        count = item.get("line_count")
        if section_type is None or type(count) is not int or not 1 <= count <= 10:
            raise ValueError("制作方案的歌词结构无效")
        result.append({"type": section_type, "line_count": count})
    if not 3 <= len(result) <= 9:
        raise ValueError("制作方案须包含 3 至 9 个歌词段落")
    return result


def _vocal_sections(data: dict, structure_plan=None) -> list[dict]:
    sections = data.get("sections")
    if not isinstance(sections, list) or not 3 <= len(sections) <= 9:
        raise ValueError("歌曲须包含 3 至 9 个段落")
    planned = _planned_structure(structure_plan)
    checked = []
    total_lines = 0
    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            raise ValueError("歌词段落格式无效")
        raw_type = str(section.get("type", "")).strip()
        name = SECTION_ALIASES.get(raw_type.lower(), SECTION_ALIASES.get(raw_type))
        if name is None:
            raise ValueError("歌词段落类型不受支持")
        lines = section.get("lines")
        if not isinstance(lines, list) or not 1 <= len(lines) <= 10:
            raise ValueError(f"{name}须有 1 至 10 句歌词")
        if any(not isinstance(line, str) or re.search(r"[\[\]【】()（）<>\r\n\\]", line)
               or not 1 <= len(re.findall(r"[\u3400-\u9fff]|[A-Za-z]+(?:['’][A-Za-z]+)*", line)) <= 16
               for line in lines):
            raise ValueError(f"{name}含过长、过短或带舞台指令的歌词")
        total_lines += len(lines)
        checked.append({"type": name, "lines": [line.strip() for line in lines]})
        if planned and (index >= len(planned) or name != planned[index]["type"]
                        or len(lines) != planned[index]["line_count"]):
            raise ValueError("歌词段落须遵守制作方案的顺序及行数")
    if not 8 <= total_lines <= 72:
        raise ValueError("全曲须有 8 至 72 句歌词")
    if planned and len(checked) != len(planned):
        raise ValueError("歌词段落数量须遵守制作方案")
    first_chorus = next((section for section in checked if section["type"] == "副歌"), None)
    final_chorus = next((section for section in reversed(checked) if section["type"] == "最终副歌"), None)
    if first_chorus and final_chorus:
        if checked.index(first_chorus) >= checked.index(final_chorus):
            raise ValueError("最终副歌须位于普通副歌之后")
        if first_chorus["lines"][0] != final_chorus["lines"][0]:
            raise ValueError("最终副歌须保留副歌核心句")
        if first_chorus["lines"] == final_chorus["lines"]:
            raise ValueError("最终副歌须回应故事变化")
    seen = {}
    for section in checked:
        name = section["type"]
        for index, line in enumerate(section["lines"], 1):
            normalized = re.sub(r"[\W_]", "", line.casefold())
            previous = seen.get(normalized)
            if previous and not (name in ("副歌", "最终副歌", "叠句")
                                 and previous[0] in ("副歌", "最终副歌", "叠句")):
                raise ValueError(f"{name}第{index}句重复了{previous[0]}第{previous[1]}句，请改成推动情节的动作或细节")
            seen[normalized] = (name, index)
    return checked


def _write_checked(prompt: str, user: str, structure_plan=None) -> dict:
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": user}]
    for _ in range(3):
        try:
            raw = llm_gateway.chat(messages, capability="json", json_object=True, max_tokens=3072,
                                   timeout=35, deadline_seconds=40, disable_thinking=True)
        except RuntimeError:
            raise ValueError("歌词模型当前不可用，请检查对话供应商后重试演唱") from None
        try:
            data = parse_object(raw)
            data["sections"] = _vocal_sections(data, structure_plan)
        except ValueError as error:
            log.warning("Lyrics structure validation failed: %s", error)
            messages = [*messages[:2], {"role": "assistant", "content": raw},
                        {"role": "user", "content": f"请修正并返回完整全曲：{error}。"}]
            continue
        return data
    raise ValueError("歌词模型未能生成结构完整的可唱歌词，请重新生成")


def generate_vocal(spec, brief: str, *, revision=None, voice_info: dict | None = None,
                   vocal_direction: str = "", structure_plan=None, hook_concept: str = "") -> tuple[dict, str]:
    user = (f"歌名参考：{spec.title}\n题材：{spec.topic}\n曲风：{spec.genre}\n"
            f"情绪：{spec.mood}\n速度：{spec.tempo} BPM\n创作简报：{brief}")
    if voice_info:
        user += ("\n声音画像创作参考（只用于适配歌曲，不代表音色克隆）："
                 + json.dumps(voice_info, ensure_ascii=False)
                 + "。若音域来源为人工自评，请作为用户自报范围处理。舒适音区可用于安排较自然的句长和重音，"
                 "不要仅凭音域推断音色、性别、身份或演唱技术。")
    if vocal_direction:
        user += "\n制作方案中的演唱与乐句方向（软性参考）：" + vocal_direction[:1600]
    planned = _planned_structure(structure_plan)
    if planned:
        user += "\n制作方案的动态段落计划（须保留顺序和各段行数）：" + json.dumps(planned, ensure_ascii=False)
    if hook_concept:
        user += "\n副歌核心表达方向（不得照抄用户未提供的参考作品）：" + hook_concept[:100]
    if revision:
        plain, instruction = revision
        user += (f"\n旧歌词：{json.dumps(plain['sections'], ensure_ascii=False)}"
                 f"\n改稿要求：{instruction}\n沿用原歌名，并保留未要求改动的故事内容。")
    draft = _write_checked(VOCAL_PROMPT, user, planned)
    data = _write_checked(VOCAL_PROMPT + "\n" + EDIT_PROMPT,
                          user + "\n初稿：" + json.dumps(draft, ensure_ascii=False), planned)
    if revision:
        original, instruction = revision
        data["sections"] = _preserve_unrequested_sections(data["sections"], original["sections"], instruction)
        data["sections"] = _vocal_sections({"sections": data["sections"]}, planned)
    title = data.get("title")
    return {"title": title.strip()[:60] if not revision and isinstance(title, str) and title.strip() else spec.title,
            "sections": data["sections"]}, "llm"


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
             voice_info: dict | None = None, key: str = "C", *, local=False) -> tuple[dict, str]:
    """Return structured lyrics. The template is available through the explicit local route."""
    if local:
        return _fallback(topic, clues, style, bpm), "template"
    voice_desc = ""
    if voice_info:
        voice_desc = (f"演唱者声线：{voice_info.get('voice_type','未知')}，"
                      f"舒适音域 {voice_info.get('min_note','')}-{voice_info.get('max_note','')}，调性 {key}。")
    spec = SongSpec(project_id="", topic=topic, genre=style, tempo=bpm, key=key)
    lyrics, engine = generate_vocal(spec, clues + "\n" + voice_desc)
    return {**lyrics, "topic": topic, "clues": clues, "style": style, "bpm": bpm}, engine


def revise(lyrics: dict, instruction: str, *, local=False) -> tuple[dict, str]:
    if not local:
        spec = SongSpec(project_id="", title=lyrics.get("title", "未命名作品"), topic=lyrics.get("topic", ""),
                        genre=lyrics.get("style", ""), mood=lyrics.get("mood", ""), tempo=lyrics.get("bpm", 88))
        updated, engine = generate_vocal(spec, lyrics.get("clues", ""), revision=(lyrics, instruction))
        return {**lyrics, **updated}, engine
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
