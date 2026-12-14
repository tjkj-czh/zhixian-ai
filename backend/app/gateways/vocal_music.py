"""ACE-Step full-song rendering on the same host as the creation worker."""

import io
import json
from math import ceil
import re
import struct
import time
import wave
from urllib.parse import urlsplit

import numpy as np
import requests

from ..core.config import settings
from . import vocal_qc


MARCH_CAPTION = (
    "Orchestral military march with steady snare and low strings under one solo lead. "
    "Brass and timpani answer between sung phrases. Keep the solo lead through the choruses. "
    "Exposed bridge, full final chorus, resolved orchestral ending."
)
UNAVAILABLE = "演唱引擎当前不可用，未生成替代配乐"
MAX_DURATION = 150
ATTEMPTS = 3
HAN = re.compile(r"[\u3400-\u9fff]")
WORDS = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")


def _singable_syllables(line: str) -> int:
    return len(HAN.findall(line)) + sum(max(1, len(re.findall(r"[aeiouy]+", word.lower().removesuffix("e"))))
                                        for word in WORDS.findall(line))


def _url() -> str:
    if not settings.MUSIC_VOCAL_PORT or not 1 <= settings.MUSIC_VOCAL_PORT <= 65535:
        raise ValueError(UNAVAILABLE)
    return f"http://127.0.0.1:{settings.MUSIC_VOCAL_PORT}"


def _session():
    client = requests.Session()
    client.trust_env = False
    if settings.MUSIC_VOCAL_API_KEY:
        client.headers["Authorization"] = "Bearer " + settings.MUSIC_VOCAL_API_KEY
    return client


def available() -> bool:
    if not vocal_qc.available():
        return False
    try:
        with _session() as client:
            health = _health(client, _url())
            return (health.get("service") == "ACE-Step API"
                    and health.get("models_initialized") is True
                    and health.get("llm_initialized") is True)
    except (ValueError, requests.RequestException, AttributeError):
        return False


def _health(client, base):
    with client.get(base + "/health", timeout=1.5, allow_redirects=False) as response:
        return response.json().get("data", {}) if response.status_code == 200 else {}


def _post(client, base, endpoint, params):
    with client.post(base + endpoint, json=params, timeout=(2, 7), allow_redirects=False) as response:
        result = response.json()
        if response.status_code != 200 or not isinstance(result, dict) or result.get("code") != 200:
            raise ValueError("演唱引擎未接受任务，请稍后重试")
        return result.get("data")


def _download(client, base, result):
    path = urlsplit(result["file"])
    if path.scheme or path.netloc or path.path != "/v1/audio" or not path.query or path.fragment:
        raise ValueError("演唱引擎返回了无法读取的音频")
    with client.get(base + path.geturl(), stream=True, timeout=(2, 10), allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("演唱音频读取失败")
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > MAX_DURATION * 48000 * 2 * 4 + 65536:
                raise ValueError("演唱音频超出大小限制")
    return bytes(data)


def _audio_info(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as audio:
            frames, rate, channels = audio.getnframes(), audio.getframerate(), audio.getnchannels()
            if audio.getsampwidth() != 2 or channels not in (1, 2) or not 16000 <= rate <= 96000:
                raise ValueError("演唱引擎返回了不支持的 WAV 格式")
            samples = np.frombuffer(audio.readframes(frames), dtype="<i2")
            if frames < 10 * rate or samples.size != frames * channels or not np.any(samples):
                raise ValueError("演唱引擎返回的音频缺失或静音")
    except (EOFError, wave.Error):
        raise ValueError("演唱引擎返回了无效的 WAV") from None
    levels = samples.astype(np.float32) / 32768.0
    rms = np.sqrt(np.mean(levels ** 2))
    tail_rms = np.sqrt(np.mean(levels[-rate * channels // 4:] ** 2))
    return {"renderer": "ace-step", "audio_kind": "vocal_mix", "duration": round(frames / rate, 2),
            "tail_relative_db": round(float(20 * np.log10(max(tail_rms, 1e-7) / rms)), 1),
            "sample_rate": rate, "channels": channels, "size_bytes": len(data)}


def _to_pcm16(data: bytes) -> bytes:
    # ACE-Step may write an IEEE float WAV even when requested format is "wav".
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("演唱引擎返回了无效的 WAV")
    fields = None
    audio = None
    offset = 12
    while offset + 8 <= len(data):
        tag, length = struct.unpack_from("<4sI", data, offset)
        start, end = offset + 8, offset + 8 + length
        if end > len(data):
            raise ValueError("演唱引擎返回了不完整的 WAV")
        if tag == b"fmt " and length >= 16:
            fields = struct.unpack_from("<HHIIHH", data, start)
        elif tag == b"data":
            audio = memoryview(data)[start:end]
        offset = end + length % 2
    if fields is None or audio is None:
        raise ValueError("演唱引擎返回了不完整的 WAV")
    codec, channels, rate, _, alignment, bits = fields
    if (codec, bits) != (3, 32):
        return data
    if channels not in (1, 2) or not 16000 <= rate <= 96000 or alignment != channels * 4 or len(audio) % alignment:
        raise ValueError("演唱引擎返回了不支持的 WAV 格式")
    samples = np.frombuffer(audio, dtype="<f4")
    if not np.isfinite(samples).all():
        raise ValueError("演唱引擎返回了异常的音频采样")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buffer.getvalue()


def _song_input(spec, plan, brief_or_lyrics, lyrics: dict | None = None) -> dict:
    # ``brief`` was part of the earlier worker adapter. Keep accepting it while
    # making the structured lyrics object the source of truth for the renderer.
    lyrics = brief_or_lyrics if lyrics is None else lyrics
    sections = [section for section in lyrics.get("sections", []) if section.get("lines")]
    if not sections:
        raise ValueError("歌词为空，无法生成演唱")
    tags = {"主歌": "Verse", "副歌": "Chorus", "预副歌": "Pre-Chorus", "最终副歌": "Final Chorus",
            "桥段": "Bridge", "桥": "Bridge", "过渡": "Bridge", "前奏": "Intro", "尾声": "Outro", "尾奏": "Outro"}
    blocks = []
    verse_number = 0
    text = "\n".join(line for section in sections for line in section["lines"])
    han, english = len(HAN.findall(text)), len(WORDS.findall(text))
    language = "zh" if han >= english and han else "en"
    beats = int(spec.meter.split("/")[0])
    bar_seconds = 60 * (2 if spec.meter == "6/8" else beats) / spec.tempo
    vocal_bars = 0
    for section in sections:
        name = section["type"].strip()
        name_without_number = re.sub(r"\s*\d+$", "", name)
        tag = tags.get(name_without_number, name_without_number.title())
        if tag not in tags.values():
            tag = "Verse"
        if tag == "Verse":
            verse_number += 1
            tag += f" {verse_number}"
        lines = section["lines"]
        if any(re.search(r"[\[\]【】<>\\\r\n]", line) or not (HAN.search(line) or WORDS.search(line))
               for line in lines):
            raise ValueError(f"{name}每行只能填写一句要唱出的歌词")
        blocks.append(f"[{tag}]\n" + "\n".join(lines))
        # Round pairs of lines together so that one long syllable budget does not add a bar to every line.
        for index in range(0, len(lines), 2):
            pair = lines[index:index + 2]
            syllables = sum(_singable_syllables(line) for line in pair)
            seconds = max(2.6 * len(pair), .38 * syllables + .55 * len(pair))
            vocal_bars += ceil(seconds / bar_seconds)
    duration = ceil((vocal_bars + 4) * bar_seconds)
    if duration > MAX_DURATION:
        raise ValueError("歌词相对当前速度过长，请缩短歌词或提高速度后重试")
    caption = ("Clean upfront " + ("Mandarin" if language == "zh" else "English") + " lead vocal, distinct vowels "
               "and consonants, minimal melisma, breath after each line. Lead starts promptly. Sing every printed line in "
               "order, once, with no spoken words or ad libs. Keep the accompaniment below the lead. "
               "Sing the last line in full before the instrumental cadence. ")
    caption += MARCH_CAPTION if plan.style == "march" else f"{spec.genre}. {spec.mood}."
    if plan.vocal_caption and plan.style != "march":
        caption += " " + plan.vocal_caption[:500]
    return {
        "task_type": "text2music", "prompt": caption, "lyrics": "\n\n".join(blocks),
        "vocal_language": language, "bpm": spec.tempo, "key_scale": f"{spec.key} {spec.mode}",
        "time_signature": str(beats), "audio_duration": duration,
        "batch_size": max(1, min(2, settings.MUSIC_VOCAL_BATCH_SIZE)), "audio_format": "wav",
        "thinking": True, "lm_backend": "pt", "lm_model_path": settings.MUSIC_VOCAL_LM_MODEL_PATH,
        "use_format": False, "use_cot_caption": False,
        "use_cot_language": False, "use_cot_metas": False,
    }


def _generate(client, base, params) -> list[bytes]:
    task = _post(client, base, "/release_task", params)
    task_id = task["task_id"]
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        entries = _post(client, base, "/query_result", {"task_id_list": [task_id]})
        entry = next((item for item in entries if item["task_id"] == task_id), None)
        if entry and entry["status"] == 1:
            result = json.loads(entry["result"]) if isinstance(entry["result"], str) else entry["result"]
            if any(item.get("lyrics") != params["lyrics"] for item in result):
                raise ValueError("演唱引擎返回的歌词与定稿不一致")
            return [_to_pcm16(_download(client, base, item)) for item in result]
        if entry and entry["status"] == 2:
            raise ValueError("演唱引擎未能完成歌曲，请稍后重试")
        time.sleep(2)
    raise ValueError("演唱生成超时，请稍后重试")


def render(spec, plan, brief_or_lyrics, lyrics: dict | None = None, *, progress=None) -> tuple[bytes, dict]:
    if not vocal_qc.available():
        raise ValueError(vocal_qc.UNAVAILABLE)
    lyrics = brief_or_lyrics if lyrics is None else lyrics
    params, base = _song_input(spec, plan, lyrics), _url()
    best = None
    try:
        with _session() as client:
            model = _health(client, base).get("loaded_model") or ""
            if model.endswith(("-sft", "-base")):
                params.update(inference_steps=32, guidance_scale=8.0, shift=1.0)
            for attempt in range(1, ATTEMPTS + 1):
                if progress and attempt > 1:
                    progress("RETRYING_VOCALS")
                candidates = _generate(client, base, {**params, "infer_method": "sde" if attempt == 2 else "ode"})
                for data in candidates:
                    info = _audio_info(data)
                    if progress:
                        progress("CHECKING_VOCALS")
                    transcript = vocal_qc.transcribe(data, params["vocal_language"])
                    check = vocal_qc.check(lyrics, transcript)
                    if check["passed"]:
                        info.update(planned_duration=params["audio_duration"], vocal_language=params["vocal_language"],
                                    lyric_match=check["match"], vocal_attempts=attempt)
                        return data, info
                    if best is None or check["match"] > best["match"]:
                        best = check
    except (requests.RequestException, KeyError, TypeError, IndexError, json.JSONDecodeError):
        raise ValueError("演唱引擎连接或响应异常，未生成替代配乐") from None
    detail = f"（{best['failed_line']}）" if best and best["failed_line"] else ""
    raise ValueError(f"演唱咬字或歌词顺序未通过校验{detail}，已重试 {ATTEMPTS - 1} 次")
