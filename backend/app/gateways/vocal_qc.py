"""Check rendered singing against the approved lyric lines in their original order."""

from functools import lru_cache
from importlib.util import find_spec
import io
import os
from pathlib import Path
import re
import unicodedata
import wave

import numpy as np

from ..core.config import settings


UNAVAILABLE = "演唱咬字校验不可用，请检查本地转写模型配置"
TOKENS = re.compile(r"[\u3400-\u9fff]|[a-z0-9]+(?:'[a-z0-9]+)*")
MIN_LYRIC_MATCH = 0.82


def available() -> bool:
    model = Path(settings.MUSIC_VOCAL_ASR_MODEL_PATH)
    return bool(settings.MUSIC_VOCAL_ASR_MODEL_PATH and all(
        (model / name).is_file() for name in ("model.bin", "config.json", "tokenizer.json")
    ) and all(find_spec(name) is not None for name in ("faster_whisper", "opencc", "pypinyin", "rapidfuzz")))


@lru_cache(maxsize=1)
def _model(path: str):
    from faster_whisper import WhisperModel

    return WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 1),
                        local_files_only=True)


def transcribe(wav: bytes, language: str) -> str:
    if not available():
        raise ValueError(UNAVAILABLE)
    try:
        with wave.open(io.BytesIO(wav), "rb") as source:
            frames = source.getnframes()
            rate = source.getframerate()
            channels = source.getnchannels()
            samples = np.frombuffer(source.readframes(frames), dtype="<i2").reshape(-1, channels)
        mono = samples.mean(axis=1, dtype=np.float32) / 32768.0
        if rate != 16000:
            positions = np.arange(len(mono) * 16000 // rate, dtype=np.float64) * (rate / 16000)
            mono = np.interp(positions, np.arange(len(mono)), mono).astype(np.float32)
        segments, _ = _model(settings.MUSIC_VOCAL_ASR_MODEL_PATH).transcribe(
            mono, language=language, beam_size=5, temperature=0, condition_on_previous_text=False,
            vad_filter=True, vad_parameters={"min_silence_duration_ms": 2500, "speech_pad_ms": 800},
        )
        return "\n".join(segment.text for segment in segments)
    except (ImportError, OSError, RuntimeError, ValueError, TypeError, wave.Error) as error:
        raise ValueError(UNAVAILABLE) from error


@lru_cache(maxsize=1)
def _simplifier():
    from opencc import OpenCC

    return OpenCC("t2s")


def _units(text: str) -> list[str]:
    from pypinyin import Style, lazy_pinyin

    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    normalized = _simplifier().convert(normalized)
    # Context resolves polyphonic Han characters. ASR can spell identical Mandarin sounds differently.
    # Singing changes pitch for musical reasons. Compare the syllable spelling
    # without lexical tones so a correctly pronounced word is not rejected for
    # the sung note, while consonant/final substitutions still fail.
    return lazy_pinyin(normalized, style=Style.NORMAL, errors=TOKENS.findall)


def check(lyrics: dict, transcript: str) -> dict:
    from rapidfuzz.distance import Levenshtein

    lines = []
    section_spans = []
    chorus_hooks = []
    offset = 0
    for section_index, section in enumerate(lyrics["sections"], 1):
        start = offset
        for line_index, line in enumerate(section["lines"], 1):
            units = _units(line)
            if line_index == 1 and units and _is_chorus(section.get("type", "")):
                chorus_hooks.append((section["type"], section_index, offset, units))
            lines.append((section["type"], line_index, units, section_index))
            offset += len(units)
        section_spans.append((section_index, section["type"], start, offset))
    expected = [unit for _, _, units, _ in lines for unit in units]
    heard = _units(transcript)
    opcodes = Levenshtein.opcodes(expected, heard)
    edits = Levenshtein.editops(expected, heard)
    owners = []
    for line_index, (_, _, units, section_index) in enumerate(lines):
        owners.extend([(line_index, section_index)] * len(units))

    section_errors = {section_index: 0 for section_index, _, _, _ in section_spans}
    line_errors = [0] * len(lines)
    for edit in edits:
        position = min(edit.src_pos, max(0, len(owners) - 1))
        if not owners:
            continue
        line_index, section_index = owners[position]
        line_errors[line_index] += 1
        section_errors[section_index] += 1

    section_results = []
    for section_index, name, start, end in section_spans:
        units_count = end - start
        errors = section_errors[section_index]
        match_rate = round(max(0, 1 - errors / max(1, units_count)), 3)
        section_results.append({"section": name, "section_index": section_index,
                                "expected_units": units_count,
                                "edits": errors, "match": match_rate,
                                "passed": bool(units_count and errors < units_count)})

    first_failed_line = next((i for i, count in enumerate(line_errors) if count), None)
    failed_line = (f"{lines[first_failed_line][0]}第{lines[first_failed_line][1]}句"
                   if first_failed_line is not None else None)

    aligned_heard_positions = _source_to_heard_positions(len(expected), opcodes)
    critical_lines = []
    for name, section_index, expected_start, units in chorus_hooks:
        heard_start = aligned_heard_positions[expected_start]
        passed_hook = _has_fuzzy_phrase_near(units, heard, heard_start, Levenshtein.distance)
        critical_lines.append({"section": name, "section_index": section_index,
                               "required_occurrences": 1, "heard_occurrences": int(passed_hook),
                               "passed": passed_hook})
        if not passed_hook:
            failed_line = f"{name}核心句"
    match = round(max(0, 1 - len(edits) / max(1, len(expected))), 3)
    sections_passed = bool(section_results) and all(section["passed"] for section in section_results)
    hooks_passed = all(item["passed"] for item in critical_lines)
    passed = bool(expected and match >= MIN_LYRIC_MATCH and sections_passed and hooks_passed)
    return {"passed": passed, "match": match, "failed_line": None if passed else failed_line,
            "sections": section_results, "critical_lines": critical_lines}


def _is_chorus(name: str) -> bool:
    normalized = re.sub(r"\s+", "", str(name)).casefold()
    if "预副歌" in normalized or "pre-chorus" in normalized or "prechorus" in normalized:
        return False
    return "副歌" in normalized or "chorus" in normalized or normalized in ("叠句", "refrain")


def _source_to_heard_positions(source_length: int, opcodes) -> list[int]:
    """Map source boundaries onto the ASR sequence using the edit alignment."""
    positions = [0] * (source_length + 1)
    for tag, source_start, source_end, heard_start, heard_end in opcodes:
        source_width = source_end - source_start
        heard_width = heard_end - heard_start
        if tag == "insert":
            positions[source_start] = heard_end
            continue
        if tag == "equal":
            for boundary in range(source_start, source_end + 1):
                positions[boundary] = heard_start + boundary - source_start
            continue
        for boundary in range(source_start, source_end + 1):
            if tag == "delete" or source_width == 0:
                positions[boundary] = heard_start
            else:
                positions[boundary] = heard_start + round(
                    (boundary - source_start) * heard_width / source_width)
    return positions


def _has_fuzzy_phrase_near(expected: list[str], heard: list[str], center: int, distance) -> bool:
    """Check the expected hook near its aligned chorus position in the transcript."""
    if not expected or not heard:
        return False
    allowed = 0 if len(expected) <= 3 else max(1, round(len(expected) * 0.12))
    radius = max(1, allowed + 1)
    first = max(0, center - radius)
    last = min(len(heard), center + radius)
    minimum = max(1, len(expected) - allowed)
    maximum = min(len(expected) + allowed, len(heard))
    for start in range(first, last + 1):
        for size in range(minimum, maximum + 1):
            if start + size <= len(heard) and distance(expected, heard[start:start + size]) <= allowed:
                return True
    return False
