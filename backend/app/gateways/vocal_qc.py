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

    lines = [(section["type"], index, _units(line)) for section in lyrics["sections"]
             for index, line in enumerate(section["lines"], 1)]
    expected = [unit for _, _, units in lines for unit in units]
    heard = _units(transcript)
    edits = Levenshtein.editops(expected, heard)
    first_edit = min(edits[0].src_pos, len(expected) - 1) if edits else len(expected)

    offset = 0
    failed_line = None
    for name, index, units in lines:
        end = offset + len(units)
        if not units or offset <= first_edit < end:
            failed_line = f"{name}第{index}句"
            break
        offset = end
    match = round(max(0, 1 - len(edits) / max(1, len(expected))), 3)
    # Singing ASR regularly confuses homophones and loses syllables under the
    # accompaniment. Keep checking the complete ordered lyric sequence, while
    # allowing a bounded error rate so one recognition error cannot reject an
    # otherwise faithful performance.
    passed = bool(expected and match >= MIN_LYRIC_MATCH)
    return {"passed": passed, "match": match, "failed_line": None if passed else failed_line}
