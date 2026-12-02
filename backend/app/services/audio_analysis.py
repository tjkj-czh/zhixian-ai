"""声音分析服务：从上传音频提取 F0/音域/音色特征（纯 numpy + wave）。

V2.0 约定：声音画像是适配约束，不是生理诊断/身份认证/克隆许可。
"""
from __future__ import annotations
import math
import numpy as np

SR = 22050
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_to_name(midi: float) -> str:
    m = int(round(midi))
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


def freq_to_midi(freq: float) -> float:
    if not freq or freq <= 0 or not math.isfinite(freq):
        return 0.0
    return 69.0 + 12.0 * math.log2(freq / 440.0)


def read_wav_mono(data: bytes, target_sr: int = SR):
    import io
    import wave
    with wave.open(io.BytesIO(data), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sampwidth == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128.0
    elif sampwidth == 2:
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 0x800000, v - 0x1000000, v)
        x = v.astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        x = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"不支持位深 {sampwidth}")
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    if sr != target_sr:
        n = max(1, int(len(x) * target_sr / sr))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.linspace(0, len(x) - 1, len(x)), x).astype(np.float32)
        sr = target_sr
    return x - float(np.mean(x)), sr


def _pitch(frame: np.ndarray, sr: int, fmin=70.0, fmax=1100.0):
    if float(np.sqrt(np.mean(frame ** 2))) < 0.008:
        return None, 0.0
    n = len(frame)
    x = frame * np.hanning(n)
    nfft = 1 << (2 * n - 1).bit_length()
    corr = np.fft.irfft(np.abs(np.fft.rfft(x, n=nfft)) ** 2, n=nfft)[:n]
    if corr[0] <= 1e-9:
        return None, 0.0
    corr /= corr[0]
    lmin, lmax = max(2, int(sr / fmax)), min(n - 2, int(sr / fmin))
    if lmax <= lmin:
        return None, 0.0
    lag = int(np.argmax(corr[lmin:lmax + 1])) + lmin
    conf = float(corr[lag])
    if conf < 0.35:
        return None, conf
    a, b, c = corr[lag - 1], corr[lag], corr[lag + 1]
    den = a - 2 * b + c
    shift = max(-0.5, min(0.5, 0.5 * (a - c) / den)) if abs(den) > 1e-12 else 0.0
    freq = sr / (lag + shift)
    return (float(freq), conf) if fmin <= freq <= fmax else (None, conf)


def analyze(data: bytes) -> dict:
    samples, sr = read_wav_mono(data)
    if len(samples) < sr * 0.3:
        raise ValueError("音频太短，至少 0.3 秒")
    win, hop = 4096, 2048
    pitches, confs, cents, lows = [], [], [], []
    for start in range(0, len(samples) - win + 1, hop):
        frame = samples[start:start + win]
        if float(np.sqrt(np.mean(frame ** 2))) < 0.01:
            continue
        f, conf = _pitch(frame, sr)
        if f:
            m = freq_to_midi(f)
            if 36 <= m <= 96:
                pitches.append(m)
                confs.append(conf)
        mag = np.abs(np.fft.rfft(frame * np.hanning(win), n=win))
        freqs = np.fft.rfftfreq(win, d=1 / sr)
        total = float(np.sum(mag)) + 1e-9
        cents.append(float(np.sum(freqs * mag) / total))
        lows.append(float(np.sum(mag[freqs < 900]) / total))
    if len(pitches) < 5:
        raise ValueError("未能检测到足够人声基频，请上传清晰清唱/哼唱")

    p, w = np.array(pitches), np.array(confs)
    lo, hi = float(np.percentile(p, 5)), float(np.percentile(p, 95))
    med = float(np.median(p))
    dev = float(np.sqrt(np.average((p - med) ** 2, weights=w)))
    brightness = float(np.clip(np.mean(cents) / 3000.0, 0, 1))
    warmth = float(np.clip(np.mean(lows), 0, 1))
    stability = float(np.clip(1.0 - dev / 4.0, 0, 1))
    center = (lo + hi) / 2
    if center >= 67:
        vtype = "女高音 / 高音区"
    elif center >= 62:
        vtype = "女中音 / 中高音区"
    elif center >= 57:
        vtype = "男高音 / 中音区"
    elif center >= 52:
        vtype = "男中音 / 中低音区"
    else:
        vtype = "男低音 / 低音区"
    if brightness > 0.62:
        vtype += "（明亮）"
    elif brightness < 0.38:
        vtype += "（低沉）"
    return {
        "min_midi": round(lo, 2), "max_midi": round(hi, 2),
        "min_note": midi_to_name(lo), "max_note": midi_to_name(hi),
        "span_semitones": round(hi - lo, 2), "median_midi": round(med, 2),
        "pitch_deviation": round(dev, 3), "brightness": round(brightness, 3),
        "warmth": round(warmth, 3), "stability": round(stability, 3),
        "voice_type": vtype, "confidence": round(float(np.mean(confs)), 3),
        "sample_count": len(pitches), "duration": round(len(samples) / sr, 2),
    }


def analyze_range_test(hits: list[float], brightness: float = 0.5) -> dict:
    valid = sorted(float(x) for x in hits if isinstance(x, (int, float)) and 30 <= x <= 100)
    if len(valid) < 2:
        raise ValueError("至少选择 2 个可稳定演唱的音高")
    lo, hi = float(np.percentile(valid, 5)), float(np.percentile(valid, 95))
    center = (lo + hi) / 2
    vtype = "女高音" if center >= 67 else "女中音" if center >= 62 else "男高音" if center >= 57 else "男中音" if center >= 52 else "男低音"
    return {
        "min_midi": round(lo, 2), "max_midi": round(hi, 2),
        "min_note": midi_to_name(lo), "max_note": midi_to_name(hi),
        "span_semitones": round(hi - lo, 2), "voice_type": vtype,
        "brightness": round(float(brightness), 3),
        "warmth": round(1 - float(brightness), 3),
        "stability": 0.8, "confidence": 0.75, "sample_count": len(valid),
    }
