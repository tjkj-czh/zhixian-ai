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

VOCAL_SECTIONS = (("主歌1", 8), ("副歌", 4), ("主歌2", 8), ("桥段", 2), ("最终副歌", 4), ("尾声", 2))
ENGLISH_SECTIONS = ("verse 1", "chorus", "verse 2", "bridge", "final chorus", "outro")
VOCAL_PROMPT = """为一首完整的原创歌曲写可唱歌词。沿用用户简报的语言、时代、场景和情绪。默认中文，用户要求英语时全曲用自然英语演唱。
开写前确定一个短场景：谁在什么地方，手上正做什么，接着发生了什么，他做了什么选择，最后看到了什么结果。把它写成听众能复述的一个片段，保持同一叙述视角和连贯的时间顺序。
主歌1写八句。前四句写人物在场景中的具体动作和眼前所求，后四句让一件可看见或听见的事打断这个动作，把人物推到下一步。
主歌2写八句。前四句接住这个打断，写人物对眼前阻碍的实际回应，后四句写回应带来的变化和后果。两段主歌各有两个四句乐句，每组都要发生新事情。
桥段收束到一个选择、动作或一句短对话。副歌第一句是能唱回来的短句，内容来自人物在这件事里的心愿。最终副歌原样唱回首句，至少改写一句来唱出这个选择的结果。
尾声回到开头同一个物件、动作或声音，写它此时有了什么变化。让听众知道开头等的事结果如何。
动作和细节要有因果：例如上一句写风吹熄灯芯，下一句写人物用手拢住火柴，再写灯重新亮起来。具体细节取自本曲场景。删掉换个题材也通用的口号、近义句和比喻堆砌，宏大的气势交给编曲。
每行一个能唱完的短句。中文优先 6 至 9 字，英语优先 3 至 7 个常用词，同段句长相近。使用自然语序、清楚的换气和发音。避免生僻字、容易念错的多音字、难读的专名、缩写和数字，专名为用户指定时保留。不要为押韵改掉自然说法。
仅输出 JSON：{"title":"歌名","sections":[{"type":"段名","lines":["歌词"]}]}。
段名和行数必须依次是主歌1（8）、副歌（4）、主歌2（8）、桥段（2）、最终副歌（4）、尾声（2）。
即使演唱语言是英文，type 字段也用上面固定的段名。副歌以外的每一句都要有自己的信息。
lines 只放要唱出的文字，每句一项。"""

EDIT_PROMPT = """你是负责歌曲定稿的词曲编辑。依据原始简报检查初稿并输出完整定稿 JSON。
在心里把两段主歌各四句一组接起来复述一遍。若只能说出场景和情绪，说不清做了什么、为何做、然后怎样，就重写缺少动作或因果的四句。检查桥段的选择是否对结尾产生影响。
逐句读出声音，修正难读的连续音节、叠砌意象、空泛口号和为押韵而倒装的表达。保留用户选定的演唱语言、故事里有效的细节和风格。
同一段句长相近，韵脚自然，给长音和换气留位置。最终副歌保留核心句并回应刚发生的事，尾声用开头的细节收束。
遵守初稿相同的六段顺序与行数。返回 {"title":"歌名","sections":[{"type":"段名","lines":["歌词"]}]}。
仅输出定稿，不输出评论、评分、舞台说明或音乐制作指令。"""


def _vocal_sections(data: dict) -> list[dict]:
    sections = data.get("sections")
    if not isinstance(sections, list) or len(sections) != len(VOCAL_SECTIONS):
        raise ValueError("按规定顺序提供六个段落")
    checked = []
    for section, (name, count), english_name in zip(sections, VOCAL_SECTIONS, ENGLISH_SECTIONS):
        if not isinstance(section, dict) or str(section.get("type")).strip().lower() not in (name, english_name):
            raise ValueError(f"缺少按顺序排列的{name}")
        lines = section.get("lines")
        if not isinstance(lines, list) or len(lines) != count:
            raise ValueError(f"{name}须有{count}句歌词")
        if any(not isinstance(line, str) or re.search(r"[\[\]【】()（）<>\r\n\\]", line)
               or not 3 <= len(re.findall(r"[\u3400-\u9fff]|[A-Za-z]+(?:['’][A-Za-z]+)*", line)) <= 12
               for line in lines):
            raise ValueError(f"{name}含过长、过短或带舞台指令的歌词")
        checked.append({"type": name, "lines": [line.strip() for line in lines]})
    if checked[1]["lines"][0] != checked[4]["lines"][0]:
        raise ValueError("两段副歌第一句必须逐字相同")
    if checked[1]["lines"] == checked[4]["lines"]:
        raise ValueError("最终副歌须至少改写一句，交代故事的结果")
    seen = {}
    for section in checked:
        name = section["type"]
        for index, line in enumerate(section["lines"], 1):
            normalized = re.sub(r"[\W_]", "", line.casefold())
            previous = seen.get(normalized)
            if previous and not ("副歌" in name and "副歌" in previous[0]):
                raise ValueError(f"{name}第{index}句重复了{previous[0]}第{previous[1]}句，请改成推动情节的动作或细节")
            seen[normalized] = (name, index)
    return checked


def _write_checked(prompt: str, user: str) -> dict:
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": user}]
    for _ in range(3):
        try:
            raw = llm_gateway.chat(messages, capability="json", json_object=True, max_tokens=3072,
                                   timeout=35, deadline_seconds=40, disable_thinking=True)
        except RuntimeError:
            raise ValueError("歌词模型当前不可用，请检查对话供应商后重试演唱") from None
        try:
            data = parse_object(raw)
            data["sections"] = _vocal_sections(data)
        except ValueError as error:
            log.warning("Lyrics structure validation failed: %s", error)
            messages = [*messages[:2], {"role": "assistant", "content": raw},
                        {"role": "user", "content": f"请修正并返回完整全曲：{error}。"}]
            continue
        return data
    raise ValueError("歌词模型未能生成结构完整的可唱歌词，请重新生成")


def generate_vocal(spec, brief: str, *, revision=None, voice_info: dict | None = None,
                   vocal_direction: str = "") -> tuple[dict, str]:
    user = (f"歌名参考：{spec.title}\n题材：{spec.topic}\n曲风：{spec.genre}\n"
            f"情绪：{spec.mood}\n速度：{spec.tempo} BPM\n创作简报：{brief}")
    if voice_info:
        user += ("\n声音画像创作参考（只用于适配歌曲，不代表音色克隆）："
                 + json.dumps(voice_info, ensure_ascii=False)
                 + "。若音域来源为人工自评，请作为用户自报范围处理。舒适音区可用于安排较自然的句长和重音，"
                 "不要仅凭音域推断音色、性别、身份或演唱技术。")
    if vocal_direction:
        user += "\n制作方案中的演唱与乐句方向（软性参考）：" + vocal_direction[:1600]
    if revision:
        plain, instruction = revision
        user += (f"\n旧歌词：{json.dumps(plain['sections'], ensure_ascii=False)}"
                 f"\n改稿要求：{instruction}\n沿用原歌名，并保留未要求改动的故事内容。")
    draft = _write_checked(VOCAL_PROMPT, user)
    data = _write_checked(VOCAL_PROMPT + "\n" + EDIT_PROMPT,
                          user + "\n初稿：" + json.dumps(draft, ensure_ascii=False))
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
