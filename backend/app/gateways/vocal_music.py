"""ACE Music full-song rendering on the same host as the creation worker."""

import io
import json
import logging
from math import ceil
import re
import struct
import time
import wave

import numpy as np
import requests

from ..core.config import settings
from ..services.pitch import midi_to_name
from . import vocal_qc


UNAVAILABLE = "演唱引擎当前不可用，未生成替代配乐"
MUSIC_UNAVAILABLE = "音乐引擎当前不可用，未生成替代样带"
log = logging.getLogger(__name__)
MAX_DURATION = 150
ATTEMPTS = 3
INITIAL_VOCAL_CANDIDATES = 2
HAN = re.compile(r"[\u3400-\u9fff]")
WORDS = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")

_STYLE_DIRECTIONS = {
    "chinese": (
        "Chinese folk-pop with restrained pentatonic color, plucked zither and airy flute replies, "
        "a warm open midrange, and a modern low end.",
        "Use lyrical Mandarin phrasing with measured ornaments. Let verses stay close, then widen the refrain without crowding the voice.",
    ),
    "bossa": (
        "Light bossa nova with syncopated nylon guitar, brushed percussion, upright bass, "
        "relaxed harmony, and a soft stereo image.",
        "Keep the vocal gently behind the beat, with subtle turns and an unforced breath. Preserve the easy groove instead of forcing a large climax.",
    ),
    "soul": (
        "Intimate R&B and neo-soul built around warm electric piano, rounded bass, syncopated drums, "
        "spacious chords, and a close vocal space.",
        "Use nuanced dynamics, syncopated delivery, and tasteful runs where a phrase invites them. Let the refrain grow through the groove and harmony.",
    ),
    "rock": (
        "Guitar-led rock with live-sounding drums, bass, audible pick and drum texture, "
        "and a clear rise from restrained verses to a wide chorus.",
        "Build vocal intensity with the band and let the final chorus release with energy while keeping the lead intelligible.",
    ),
    "dance": (
        "Melodic electronic dance-pop with a steady pulse, defined kick and bass, bright layered synths, "
        "and a clear build into each chorus.",
        "Keep the vocal rhythmically precise and melodic, with concise phrases locked to the groove. Release the build cleanly into the hook.",
    ),
    "lofi": (
        "Relaxed lo-fi hip-hop with understated dusty drums, warm keys, rounded bass, "
        "subtle room texture, and an uncluttered arrangement.",
        "Use conversational rhythm-aware phrasing and restrained dynamics. Add small changes in the refrain while keeping the track close and calm.",
    ),
    "cinematic": (
        "Cinematic orchestral pop with evolving strings, grounded low end, selective percussion, "
        "layered depth, and a gradual build to a resolved climax.",
        "Shape the lead from intimate storytelling to a broader final refrain, with space for the orchestra to answer between phrases.",
    ),
    "folk": (
        "Acoustic narrative folk led by natural-sounding guitar, warm supporting layers, "
        "restrained percussion, and generous space around the singer.",
        "Favor conversational storytelling and flexible phrase endings. Let the refrain feel earned through harmony and arrangement rather than volume alone.",
    ),
    "pop": (
        "Melodic Mandarin pop with a clear central hook, balanced piano or guitar, a steady rhythm section, "
        "and a purposeful verse-to-chorus lift.",
        "Keep the melody direct and memorable, with expressive natural phrasing and a clean, resolved ending.",
    ),
    "march": (
        "Orchestral anthem with a steady marching snare, low strings, bold brass calls, "
        "and percussion that grows into the final refrain.",
        "Use a clear commanding lead. Let brass answer between phrases and resolve with the full ensemble after the last sung line.",
    ),
}

_MOOD_DIRECTIONS = {
    "gentle": "Keep the emotional delivery warm, close, and unforced.",
    "uplifting": "Let the harmony and delivery gain brightness and forward motion.",
    "bold": "Build conviction and scale through the vocal and arrangement together.",
    "melancholy": "Keep the expression reflective, with controlled dynamics and room for the lyric.",
}

_ENERGY_DIRECTIONS = {
    "soft": "Use restrained dynamics and sparse supporting layers.",
    "medium": "Balance intimacy with a clear, measured chorus lift.",
    "strong": "Create a decisive dynamic rise while keeping the lead intelligible.",
}


_SECTION_NAMES = {
    "前奏": "Intro", "主歌": "Verse", "副歌": "Chorus", "叠句": "Refrain", "预副歌": "Pre-Chorus",
    "最终副歌": "Final Chorus", "桥段": "Bridge", "桥": "Bridge", "过渡": "Bridge",
    "尾声": "Outro", "尾奏": "Outro",
}


def compile_music_prompt(
    spec,
    plan,
    language: str,
    section_types: list[str],
    *,
    instrumental: bool = False,
    creative_brief: str = "",
) -> str:
    """Compile the current style, expression, and song structure into an ACE Music caption."""
    style = _STYLE_DIRECTIONS.get(plan.style, _STYLE_DIRECTIONS["pop"])
    language_name = {"zh": "Mandarin", "en": "English"}.get(language, language)
    if instrumental:
        parts = ["Create a complete original instrumental piece with no vocals.", style[0],
                 _MOOD_DIRECTIONS.get(plan.mood, _MOOD_DIRECTIONS["gentle"]),
                 _ENERGY_DIRECTIONS.get(plan.energy, _ENERGY_DIRECTIONS["medium"])]
    else:
        parts = [f"Create a complete original {language_name} song.", style[0],
                 _MOOD_DIRECTIONS.get(plan.mood, _MOOD_DIRECTIONS["gentle"]),
                 _ENERGY_DIRECTIONS.get(plan.energy, _ENERGY_DIRECTIONS["medium"]), style[1]]
    if spec.tempo:
        parts.append(f"Follow the planned tempo of {spec.tempo} BPM and {spec.meter} meter.")
    if plan.lead:
        lead = plan.lead.replace("_", " ")
        parts.append(f"Use {lead} as a supporting melodic color, leaving the main hook clear.")
    if section_types:
        structure = []
        for section in section_types:
            name = re.sub(r"\s*\d+$", "", str(section).strip())
            base = _SECTION_NAMES.get(name, name)
            suffix = " " + section[len(name):].strip() if section.startswith(name) else ""
            label = (base + suffix).strip()
            if label and label not in structure:
                structure.append(label)
        if structure:
            parts.append("Develop the piece through these sections in order: " + " -> ".join(structure) + ".")
    if not instrumental:
        parts.append("Give the chorus a concise, memorable melodic hook that returns naturally, with accompaniment supporting the lead.")
        voice_profile = getattr(plan, "voice_profile", None)
        if voice_profile:
            low, high = (midi_to_name(note) for note in voice_profile.range_midi)
            comfort_low, comfort_high = (midi_to_name(note) for note in voice_profile.comfort_midi)
            basis = "measured" if voice_profile.range_basis == "measured" else "self-reported"
            parts.append(
                f"Soft range guidance from a {basis} profile around {low}–{high}. "
                f"Favor the comfort area {comfort_low}–{comfort_high} and mostly stepwise phrases, "
                "with occasional higher notes only when the story calls for them. "
                "This does not provide precise pitch control. Use the model's natural singer voice."
            )
    if plan.vocal_caption:
        direction = re.sub(r"\s+", " ", plan.vocal_caption).strip()
        if direction:
            parts.append("Additional production direction: " + direction[:360])
    if instrumental:
        direction = re.sub(r"\s+", " ", creative_brief).strip()
        if direction:
            parts.append("Creative concept: " + direction[:240])
        parts.append("Develop the arrangement with clear section contrast and a natural instrumental ending.")
    else:
        parts.append("Keep the lead vocal intelligible above the accompaniment and finish after the full final sung line.")
    return " ".join(parts)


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
    return client


def available() -> bool:
    if not vocal_qc.available():
        return False
    return engine_available()


def engine_available() -> bool:
    try:
        with _session() as client:
            base = _url()
            identity = _get_json(client, base, "/api/identity", timeout=1.5)
            if identity.get("service") != "acemusic":
                return False
            info = _get_json(client, base, "/api/info", timeout=1.5)
            return info.get("readiness") == "ready"
    except (ValueError, requests.RequestException, AttributeError):
        return False


def _get_json(client, base, endpoint, *, timeout=(3, 15)):
    with client.get(base + endpoint, timeout=timeout, allow_redirects=False) as response:
        result = response.json()
        if response.status_code != 200 or not isinstance(result, dict):
            raise ValueError("ACE Music returned an invalid response")
        return result


def _post(client, base, endpoint, params):
    with client.post(base + endpoint, json=params, timeout=(5, 30), allow_redirects=False) as response:
        result = response.json()
        if response.status_code not in (200, 202) or not isinstance(result, dict):
            detail = result.get("error", "") if isinstance(result, dict) else ""
            raise ValueError("ACE Music未接受任务" + (f"：{str(detail)[:160]}" if detail else ""))
        return result


def _download(client, base, session_id):
    endpoint = f"/api/sessions/{session_id}/wav"
    with client.get(base + endpoint, stream=True, timeout=(5, 120), allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("ACE Music音频读取失败")
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > MAX_DURATION * 48000 * 2 * 4 + 65536:
                raise ValueError("ACE Music音频超出大小限制")
    return bytes(data)


def _decode_wav_samples(data):
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("演唱引擎返回了无效的 WAV")
    fields = audio = None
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
    if channels not in (1, 2) or not 16000 <= rate <= 96000:
        raise ValueError("演唱引擎返回了不支持的 WAV 格式")
    width = bits // 8
    if alignment != channels * width or width not in (1, 2, 3, 4) or len(audio) % alignment:
        raise ValueError("演唱引擎返回了不完整的 WAV")
    if codec == 1 and bits == 8:
        levels = (np.frombuffer(audio, dtype=np.uint8).astype(np.float32) - 128) / 128
    elif codec == 1 and bits == 16:
        levels = np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768
    elif codec == 1 and bits == 24:
        packed = np.frombuffer(audio, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        samples = packed[:, 0] | (packed[:, 1] << 8) | (packed[:, 2] << 16)
        samples = (samples ^ 0x800000) - 0x800000
        levels = samples.astype(np.float32) / 8388608
    elif codec == 1 and bits == 32:
        levels = np.frombuffer(audio, dtype="<i4").astype(np.float32) / 2147483648
    elif codec == 3 and bits == 32:
        levels = np.frombuffer(audio, dtype="<f4")
        if not np.isfinite(levels).all():
            raise ValueError("演唱引擎返回了异常的音频采样")
    else:
        raise ValueError("演唱引擎返回了不支持的 WAV 格式")
    return channels, rate, bits, levels


def _audio_info(data):
    try:
        channels, rate, bits, levels = _decode_wav_samples(data)
    except (EOFError, wave.Error, struct.error):
        raise ValueError("演唱引擎返回了无效的 WAV") from None
    frames = levels.size // channels
    if frames < 10 * rate or not np.any(levels):
        raise ValueError("演唱引擎返回的音频缺失或静音")
    rms = np.sqrt(np.mean(levels ** 2))
    tail_rms = np.sqrt(np.mean(levels[-rate * channels // 4:] ** 2))
    return {"renderer": "ace-music-v1-flash", "audio_kind": "vocal_mix", "duration": round(frames / rate, 2),
            "tail_relative_db": round(float(20 * np.log10(max(tail_rms, 1e-7) / rms)), 1),
            "sample_rate": rate, "channels": channels, "bit_depth": bits,
            "size_bytes": len(data)}


def _to_pcm16(data: bytes) -> bytes:
    # ACE Music writes 24-bit PCM WAV files. Normalize supported formats to PCM16.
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
    if channels not in (1, 2) or not 16000 <= rate <= 96000:
        raise ValueError("演唱引擎返回了不支持的 WAV 格式")
    if codec == 1 and bits == 16:
        if alignment != channels * 2 or len(audio) % alignment:
            raise ValueError("演唱引擎返回了不完整的 WAV")
        return data
    if codec == 1 and bits in (8, 24, 32):
        bytes_per_sample = bits // 8
        if alignment != channels * bytes_per_sample or len(audio) % alignment:
            raise ValueError("演唱引擎返回了不完整的 WAV")
        if bits == 8:
            samples = (np.frombuffer(audio, dtype=np.uint8).astype(np.int16) - 128) << 8
        elif bits == 24:
            packed = np.frombuffer(audio, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            samples = packed[:, 0] | (packed[:, 1] << 8) | (packed[:, 2] << 16)
            samples = ((samples ^ 0x800000) - 0x800000) >> 8
        else:
            samples = np.frombuffer(audio, dtype="<i4").astype(np.int64) >> 16
    elif codec == 3 and bits == 32:
        if alignment != channels * 4 or len(audio) % alignment:
            raise ValueError("演唱引擎返回了不完整的 WAV")
        samples = np.frombuffer(audio, dtype="<f4")
        if not np.isfinite(samples).all():
            raise ValueError("演唱引擎返回了异常的音频采样")
        samples = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    else:
        raise ValueError("演唱引擎返回了不支持的 WAV 格式")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(np.asarray(samples, dtype="<i2").tobytes())
    return buffer.getvalue()


def _song_input(spec, plan, brief_or_lyrics, lyrics: dict | None = None) -> dict:
    # ``brief`` was part of the earlier worker adapter. Keep accepting it while
    # making the structured lyrics object the source of truth for the renderer.
    lyrics = brief_or_lyrics if lyrics is None else lyrics
    sections = [section for section in lyrics.get("sections", []) if section.get("lines")]
    if not sections:
        raise ValueError("歌词为空，无法生成演唱")
    tags = {"主歌": "Verse", "副歌": "Chorus", "叠句": "Refrain", "预副歌": "Pre-Chorus", "最终副歌": "Final Chorus",
            "桥段": "Bridge", "桥": "Bridge", "过渡": "Bridge", "前奏": "Intro", "尾声": "Outro", "尾奏": "Outro"}
    blocks = []
    verse_number = 0
    text = "\n".join(line for section in sections for line in section["lines"])
    han, english = len(HAN.findall(text)), len(WORDS.findall(text))
    language = "zh" if han >= english and han else "en"
    bar_seconds = 60 * _beats_per_bar(spec.meter) / spec.tempo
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
    caption = compile_music_prompt(spec, plan, language, [tag for block in blocks
                                                          for tag in [block.splitlines()[0][1:-1]]])
    return {
        "prompt": caption, "lyrics": "\n\n".join(blocks),
        "vocal_language": language, "bpm": spec.tempo, "key_scale": f"{spec.key} {spec.mode}",
        "time_signature": str(int(spec.meter.partition("/")[0])), "audio_duration": duration,
    }


def _beats_per_bar(meter: str) -> float:
    """Return the metronome beats used for duration estimates in one bar."""
    numerator, _, denominator = meter.partition("/")
    try:
        top, bottom = int(numerator), int(denominator)
        return 2.0 if meter == "6/8" else top * 4 / bottom
    except (ValueError, ZeroDivisionError):
        return 4.0


def _instrumental_duration(spec) -> int:
    bars = 40
    return min(MAX_DURATION, max(10, ceil(60 * _beats_per_bar(spec.meter) * bars / spec.tempo)))


def _instrumental_input(spec, plan, brief: str) -> dict:
    sections = ["Intro", "Verse", "Chorus", "Verse 2", "Chorus", "Bridge", "Final Chorus", "Outro"]
    return {
        "prompt": compile_music_prompt(spec, plan, "zh", sections, instrumental=True,
                                        creative_brief=brief),
        # The locked /release_task API detects instrumental generation from this marker.
        "lyrics": "[Instrumental]",
        "vocal_language": "zh",
        "bpm": spec.tempo,
        "key_scale": f"{spec.key} {spec.mode}",
        "time_signature": str(int(spec.meter.split("/")[0])),
        "audio_duration": _instrumental_duration(spec),
    }


def _generate(client, base, params) -> list[dict]:
    lyrics = params.get("lyrics", "")
    if lyrics.strip() == "[Instrumental]":
        lyrics = ""
    request = {
        "caption": params["prompt"],
        "lyrics": lyrics,
        "duration": int(params["audio_duration"]),
        "bpm": float(params["bpm"]),
        "keyscale": params["key_scale"],
        "timesignature": int(params["time_signature"]),
        "seed": -1,
        "streaming": True,
        "concurrency": 1,
    }
    session = _post(client, base, "/api/sessions", request)
    session_id = session.get("id")
    if not isinstance(session_id, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", session_id):
        raise ValueError("ACE Music returned an invalid session ID")
    deadline = time.monotonic() + max(900, int(params["audio_duration"]) * 8)
    since = 0
    while time.monotonic() < deadline:
        events = _get_json(
            client, base, f"/api/sessions/{session_id}/events?since={since}&progress=1",
            timeout=(5, 30),
        )
        if not isinstance(events.get("events"), list):
            raise ValueError("ACE Music returned an invalid event list")
        for event in events["events"]:
            if not isinstance(event, dict):
                raise ValueError("ACE Music returned an invalid event")
            since = max(since, int(event.get("seq", since)))
            if event.get("event") == "error":
                message = re.sub(r"\s+", " ", str(event.get("message", ""))).strip()
                raise ValueError("ACE Music生成失败" + (f"：{message[:160]}" if message else ""))
        status = events.get("status")
        if status == "complete":
            final_session = _get_json(client, base, f"/api/sessions/{session_id}")
            options = final_session.get("options", {})
            info = _get_json(client, base, "/api/info")
            provider = {
                "session_id": session_id,
                "model": "ACE Music V1 Flash",
                "seed": options.get("seed"),
                "flash_precision": info.get("flash_precision"),
            }
            return [{"audio": _download(client, base, session_id), "provider": provider}]
        if status in ("failed", "stopped", "paused"):
            raise ValueError(f"ACE Music歌曲状态为{status}")
        time.sleep(2)
    raise ValueError("ACE Music演唱生成超时")


def _render(params: dict, *, audio_kind: str, lyrics: dict | None = None, progress=None) -> tuple[bytes, dict]:
    if not engine_available():
        raise ValueError(MUSIC_UNAVAILABLE)
    if lyrics is not None and not vocal_qc.available():
        raise ValueError(vocal_qc.UNAVAILABLE)
    base = _url()
    best = None
    candidate_evaluations = []
    candidate_index = 0
    try:
        with _session() as client:
            identity = _get_json(client, base, "/api/identity")
            if identity.get("service") != "acemusic":
                raise ValueError("当前端口未运行ACE Music服务")
            health = _get_json(client, base, "/api/info")
            if health.get("readiness") != "ready":
                raise ValueError("ACE Music模型尚未就绪")
            loaded_model = "ACE Music V1 Flash"
            for attempt in range(1, ATTEMPTS + 1):
                if progress and attempt > 1:
                    progress("RETRYING_VOCALS")
                request = dict(params)
                # The installed CLI's --concurrency groups work and does not
                # create multiple songs. Each call below opens a separate ACE
                # session. Keep the requests serial for the local 8 GB GPU.
                candidate_count = (INITIAL_VOCAL_CANDIDATES if attempt == 1 else 1) if lyrics else 1
                passing_candidates = []
                for _ in range(candidate_count):
                    candidate_index += 1
                    try:
                        candidates = _generate(client, base, request)
                    except (requests.RequestException, ValueError, KeyError, TypeError, IndexError) as error:
                        detail = re.sub(r"\s+", " ", str(error)).strip()[:160]
                        log.warning("ACE candidate %s generation failed: %s", candidate_index, detail)
                        candidate_evaluations.append({
                            "candidate_index": candidate_index,
                            "attempt": attempt,
                            "passed": False,
                            "error": detail,
                        })
                        continue
                    if not candidates:
                        candidate_evaluations.append({
                            "candidate_index": candidate_index,
                            "attempt": attempt,
                            "passed": False,
                            "error": "ACE Music returned no completed song",
                        })
                        continue
                    for candidate in candidates:
                        provider = candidate.get("provider") or {} if isinstance(candidate, dict) else {}
                        try:
                            data = candidate["audio"]
                            info = _audio_info(data)
                        except (ValueError, KeyError, TypeError, IndexError) as error:
                            detail = re.sub(r"\s+", " ", str(error)).strip()[:160]
                            log.warning("ACE candidate %s audio validation failed: %s", candidate_index, detail)
                            candidate_evaluations.append({
                                "candidate_index": candidate_index,
                                "attempt": attempt,
                                "session_id": provider.get("session_id"),
                                "seed": provider.get("seed"),
                                "generated": True,
                                "passed": False,
                                "error": detail,
                            })
                            continue
                        info["audio_kind"] = audio_kind
                        check = None
                        if lyrics is not None:
                            if progress:
                                progress("CHECKING_VOCALS")
                            transcript = vocal_qc.transcribe(_to_pcm16(data), params["vocal_language"])
                            check = vocal_qc.check(lyrics, transcript)
                            candidate_evaluations.append({
                                "candidate_index": candidate_index,
                                "attempt": attempt,
                                "session_id": provider.get("session_id"),
                                "seed": provider.get("seed"),
                                "generated": True,
                                "match": check["match"],
                                "passed": check["passed"],
                                "failed_line": check.get("failed_line"),
                                "sections": check.get("sections", []),
                                "critical_lines": check.get("critical_lines", []),
                            })
                        if lyrics is None or check["passed"]:
                            info.update(planned_duration=params["audio_duration"],
                                        vocal_language=params["vocal_language"],
                                        vocal_attempts=attempt if lyrics is not None else None,
                                        lyric_match=check["match"] if check else None,
                                        generation={
                                            "service_loaded_model": loaded_model or None,
                                            "flash_precision": health.get("flash_precision"),
                                            "request_parameters": request,
                                            "candidate_index": candidate_index,
                                            "provider_result": candidate["provider"],
                                        })
                            if lyrics is None:
                                return data, info
                            passing_candidates.append((check["match"], data, info))
                        if lyrics is not None and (best is None or check["match"] > best["match"]):
                            best = check
                if passing_candidates:
                    # This chooses only by measured lyric fidelity. The
                    # available checks do not rank artistic quality.
                    _, data, info = max(passing_candidates, key=lambda item: item[0])
                    info["generation"]["candidate_evaluations"] = candidate_evaluations
                    info["generation"]["candidate_attempts"] = candidate_index
                    info["generation"]["candidates_generated"] = sum(
                        item.get("generated") is True for item in candidate_evaluations)
                    return data, info
    except (requests.RequestException, KeyError, TypeError, IndexError, json.JSONDecodeError):
        log.exception("ACE Music render failed")
        raise ValueError("演唱引擎连接或响应异常，未生成替代配乐") from None
    detail = f"（{best['failed_line']}）" if best and best["failed_line"] else ""
    if lyrics is None:
        raise ValueError(MUSIC_UNAVAILABLE)
    raise ValueError(f"演唱咬字或歌词顺序未通过校验{detail}，已重试 {ATTEMPTS - 1} 次")


def render(spec, plan, brief_or_lyrics, lyrics: dict | None = None, *, progress=None) -> tuple[bytes, dict]:
    lyrics = brief_or_lyrics if lyrics is None else lyrics
    params = _song_input(spec, plan, lyrics)
    return _render(params, audio_kind="vocal_mix", lyrics=lyrics, progress=progress)


def render_instrumental(spec, plan, brief: str, *, progress=None) -> tuple[bytes, dict]:
    params = _instrumental_input(spec, plan, brief)
    return _render(params, audio_kind="instrumental_music", progress=progress)
