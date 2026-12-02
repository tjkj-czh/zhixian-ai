"""音频合成：ScoreIR/歌词结构 → WAV bytes（纯 numpy）。

V2.0：专业路线以 ScoreIR 为真源；此处为规则合成基线，渲染为确定性 WAV。
"""
from __future__ import annotations
import io
import re
import wave
import numpy as np

SR = 22050
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]


def note_to_midi(name: str) -> int:
    m = re.match(r"([A-G]#?)(-?\d)", name)
    if not m:
        return 60
    return (int(m.group(2)) + 1) * 12 + NOTE_NAMES.index(m.group(1))


def midi_to_freq(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def _adsr(n: int, sr: int = SR):
    a, d, r = max(1, int(n * .06)), max(1, int(n * .12)), max(1, int(n * .25))
    s = max(0, n - a - d - r)
    env = np.concatenate([np.linspace(0, 1, a), np.linspace(1, .7, d), np.full(s, .7), np.linspace(.7, 0, r)])
    if len(env) < n:
        env = np.pad(env, (0, n - len(env)))
    return env[:n]


def _tone(freq: float, dur: float, wave_type="sine", vol=.5):
    n = max(1, int(dur * SR))
    t = np.linspace(0, dur, n, endpoint=False)
    if wave_type == "triangle":
        w = (2 / np.pi) * np.arcsin(np.sin(2 * np.pi * freq * t))
    elif wave_type == "soft":
        w = np.sin(2 * np.pi * freq * t) + .35 * np.sin(4 * np.pi * freq * t) + .18 * np.sin(6 * np.pi * freq * t)
    else:
        w = np.sin(2 * np.pi * freq * t)
    return (w * _adsr(n) * vol).astype(np.float32)


def _kick(dur=.18):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 150 * np.exp(-18 * t) + 45
    return (np.sin(2 * np.pi * f * t) * np.exp(-12 * t) * .7).astype(np.float32)


def _hat(dur=.08):
    n = int(dur * SR)
    return (np.random.uniform(-1, 1, n) * np.exp(-40 * np.linspace(0, dur, n)) * .12).astype(np.float32)


def _mix(buf: np.ndarray, sound: np.ndarray, at: int):
    end = at + len(sound)
    if at >= len(buf) or end <= 0:
        return
    seg = buf[max(0, at):min(len(buf), end)]
    src = sound[max(0, -at):min(len(sound), len(buf) - at)]
    seg[:] += src[:len(seg)]


def _scale(key: str, is_minor: bool):
    root = note_to_midi(f"{key}4")
    sc = MINOR if is_minor else MAJOR
    return [root - 12 + s for s in sc] + [root + s for s in sc] + [root + 12 + s for s in sc]


def _melody(line_len: int, chorus: bool, mood: str, scale: list, seed: int):
    rng = np.random.RandomState(seed % (2 ** 31))
    count = min(8, max(4, line_len // 2))
    lo = 7 if chorus else 4
    hi = 13 if chorus else 10
    if any(k in mood for k in ("悲", "壮", "沉")):
        hi -= 1
    idx = rng.randint(lo, min(hi, len(scale) - 1), size=count)
    cleaned = [int(idx[0])]
    for v in idx[1:]:
        v = int(v)
        if abs(v - cleaned[-1]) > 3:
            v = cleaned[-1] + (1 if v > cleaned[-1] else -1)
        cleaned.append(max(2, min(len(scale) - 2, v)))
    return [scale[i] for i in cleaned]


def render(lyrics: dict, key: str = "C", is_minor: bool = False,
           bpm: int = 88, style: str = "抒情流行") -> tuple[bytes, dict]:
    """渲染 WAV，返回 (bytes, info)。"""
    beat = 60.0 / max(40, min(200, bpm))
    bar = beat * 4
    sc = _scale(key, is_minor)
    mood = lyrics.get("mood", "") or ""
    sections = lyrics.get("sections", [])
    if not sections:
        raise ValueError("歌词结构为空")

    total_lines = sum(len(s.get("lines", [])) for s in sections)
    duration = max(8.0, total_lines * bar * .55)
    buf = np.zeros(int(duration * SR), dtype=np.float32)
    cursor = 0.0
    progressions = ([[0, 5, 3, 4], [0, 3, 4, 3]] if is_minor else [[0, 5, 3, 4], [0, 4, 5, 3]])
    ci = 0

    for si, sec in enumerate(sections):
        stype = sec.get("type", "")
        chorus = "副歌" in stype
        for li, line in enumerate(sec.get("lines", [])):
            if isinstance(line, dict):
                text = line.get("text", "")
            else:
                text = str(line)
            chord = progressions[si % len(progressions)]
            root_shift = chord[ci % len(chord)]
            ci += 1
            chord_root = sc[3 + root_shift]
            for cn in [chord_root, chord_root + (3 if is_minor else 4), chord_root + 7]:
                _mix(buf, _tone(midi_to_freq(cn), bar * .95, vol=.055), int(cursor * SR))
            _mix(buf, _tone(midi_to_freq(sc[0] + root_shift - 12), beat * 1.8, "triangle", .16), int(cursor * SR))
            mel = _melody(len(text), chorus, mood, sc, si * 100 + li)
            nd = (bar * .82) / max(1, len(mel))
            for ni, midi in enumerate(mel):
                _mix(buf, _tone(midi_to_freq(midi), nd * .92, "soft" if chorus else "sine", .18 if chorus else .13),
                     int((cursor + ni * nd) * SR))
            for b in range(4):
                if b in (0, 2):
                    _mix(buf, _kick(), int((cursor + b * beat) * SR))
                _mix(buf, _hat(), int((cursor + b * beat + beat / 2) * SR))
            cursor += bar
            if cursor >= duration - bar:
                break
        if cursor >= duration - bar:
            break

    peak = float(np.max(np.abs(buf))) + 1e-8
    buf = buf / peak * .82
    fade = int(SR * .4)
    buf[:fade] *= np.linspace(0, 1, fade)
    buf[-fade:] *= np.linspace(1, 0, fade)
    pcm = (np.clip(buf, -1, 1) * 32767).astype("<i2")

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return out.getvalue(), {"duration": round(len(pcm) / SR, 2), "sample_rate": SR, "size_bytes": len(pcm) * 2}
