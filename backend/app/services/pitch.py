"""音高与声学分析引擎（NumPy 实现，无外部模型依赖）。

设计要点：
- `PitchAnalysisEngine` 是统一接口，自动相关（基线/对照）与 YIN 均实现该接口；
  后续接入 pYIN / CREPE / RMVPE 只需新增实现并在 `get_engine` 注册，不改调用方。
- 只输出实际测量到的字段。音准评分需要目标音高，自由演唱一律返回 None；
  人工自评不产生任何声学测量值。
- 不根据音高区间推断性别或专业声部，只给出中性的"音区位置"。
"""
from __future__ import annotations

import io
import math
import wave
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Protocol

import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
ANALYSIS_VERSION = "zx-pitch-2.0.0"
UPLOAD_ANALYSIS_VERSION = "zx-pitch-2.0.2"


# --------------------------------------------------------------------------- 异常


class AudioRejected(ValueError):
    """音频不可用于分析。`code` 供 API 映射为稳定错误码。"""

    def __init__(self, message: str, code: str = "audio_rejected", details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


# --------------------------------------------------------------------------- 工具


def midi_to_name(midi: float | None) -> str | None:
    if midi is None:
        return None
    m = int(round(float(midi)))
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


def freq_to_midi(freq: float) -> float | None:
    if not freq or freq <= 0 or not math.isfinite(freq):
        return None
    return 69.0 + 12.0 * math.log2(freq / 440.0)


def register_descriptor(median_midi: float | None) -> str | None:
    """中性音区描述。刻意不输出声部/性别结论。"""
    if median_midi is None:
        return None
    if median_midi < 52:
        return "低音区"
    if median_midi < 60:
        return "中低音区"
    if median_midi < 67:
        return "中音区"
    if median_midi < 74:
        return "中高音区"
    return "高音区"


def _iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------- WAV 解析


@dataclass(frozen=True)
class WavInfo:
    sample_rate: int
    channels: int
    bit_depth: int
    audio_format: str
    frames: int
    duration: float
    data_bytes: int

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class AudioLimits:
    min_seconds: float = 3.0
    max_seconds: float = 60.0
    min_sample_rate: int = 8000
    max_sample_rate: int = 96000
    max_decoded_samples: int = 3_000_000
    max_channels: int = 2
    max_bytes: int = 20 * 1024 * 1024


def _iter_riff_chunks(data: bytes):
    if len(data) < 44:
        raise AudioRejected("音频文件不完整，不是有效的 WAV", "wav_header_invalid")
    if data[0:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise AudioRejected("文件不是 RIFF/WAVE 格式", "wav_header_invalid")
    declared = int.from_bytes(data[4:8], "little") + 8
    if declared > len(data):
        raise AudioRejected("WAV 文件被截断（声明长度大于实际内容）", "wav_truncated")
    pos = 12
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        body = pos + 8
        end = body + size
        if end > len(data):
            raise AudioRejected("WAV 分块长度越界，文件可能已损坏", "wav_truncated")
        yield cid, data[body:end]
        pos = end + (size & 1)


def parse_wav(data: bytes, limits: AudioLimits | None = None,
              target_sr: int = 22050) -> tuple[np.ndarray, int, WavInfo]:
    """严格解析 PCM / IEEE float WAV，并执行全部准入校验。"""
    limits = limits or AudioLimits()
    if not data:
        raise AudioRejected("上传内容为空，请选择有效的 WAV 文件", "empty_file")
    if len(data) > limits.max_bytes:
        raise AudioRejected(
            f"文件过大（上限 {limits.max_bytes // (1024 * 1024)}MB）",
            "file_too_large", {"max_bytes": limits.max_bytes},
        )

    fmt = None
    pcm = None
    for cid, body in _iter_riff_chunks(data):
        if cid == b"fmt ":
            if len(body) < 16:
                raise AudioRejected("WAV fmt 分块损坏", "wav_header_invalid")
            fmt = body
        elif cid == b"data":
            pcm = body
    if fmt is None or pcm is None:
        raise AudioRejected("WAV 缺少 fmt 或 data 分块", "wav_header_invalid")

    audio_format = int.from_bytes(fmt[0:2], "little")
    channels = int.from_bytes(fmt[2:4], "little")
    sample_rate = int.from_bytes(fmt[4:8], "little")
    byte_rate = int.from_bytes(fmt[8:12], "little")
    block_align = int.from_bytes(fmt[12:14], "little")
    bit_depth = int.from_bytes(fmt[14:16], "little")

    if audio_format not in (1, 3):
        raise AudioRejected("仅支持 PCM 或 IEEE Float 编码的 WAV", "wav_encoding_unsupported")
    if channels < 1 or channels > limits.max_channels:
        raise AudioRejected(f"声道数不支持（1–{limits.max_channels}）", "wav_channels_unsupported")
    if bit_depth not in (8, 16, 24, 32):
        raise AudioRejected("位深不支持（8/16/24/32）", "wav_bitdepth_unsupported")
    if audio_format == 3 and bit_depth not in (32, 64):
        raise AudioRejected("Float WAV 位深必须为 32 或 64", "wav_bitdepth_unsupported")
    if not (limits.min_sample_rate <= sample_rate <= limits.max_sample_rate):
        raise AudioRejected(
            f"采样率 {sample_rate}Hz 不在支持范围（{limits.min_sample_rate}–{limits.max_sample_rate}Hz）",
            "wav_samplerate_unsupported",
        )
    expected_align = channels * (bit_depth // 8)
    if block_align != expected_align or byte_rate != sample_rate * expected_align:
        raise AudioRejected("WAV 头部字节率/块对齐与声道位深不一致", "wav_header_invalid")

    frame_bytes = expected_align
    frames = len(pcm) // frame_bytes
    if frames <= 0:
        raise AudioRejected("音频不含任何采样帧", "empty_audio")
    usable = frames * frame_bytes
    pcm = pcm[:usable]

    duration = frames / sample_rate
    if duration < limits.min_seconds:
        raise AudioRejected(
            f"音频太短（{duration:.1f} 秒），至少需要 {limits.min_seconds:.0f} 秒",
            "audio_too_short", {"duration": round(duration, 2), "min_seconds": limits.min_seconds},
        )
    if duration > limits.max_seconds:
        raise AudioRejected(
            f"音频过长（{duration:.1f} 秒），最长支持 {limits.max_seconds:.0f} 秒",
            "audio_too_long", {"duration": round(duration, 2), "max_seconds": limits.max_seconds},
        )
    if frames > limits.max_decoded_samples:
        raise AudioRejected("解码采样数超过上限", "audio_too_many_samples",
                            {"frames": frames, "max": limits.max_decoded_samples})

    if audio_format == 1:
        if bit_depth == 8:
            x = (np.frombuffer(pcm, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif bit_depth == 16:
            x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        elif bit_depth == 24:
            b = np.frombuffer(pcm, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
            v = np.where(v >= 0x800000, v - 0x1000000, v)
            x = v.astype(np.float32) / 8388608.0
        else:
            x = np.frombuffer(pcm, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        x = np.frombuffer(pcm, dtype="<f4" if bit_depth == 32 else "<f8").astype(np.float32)

    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)

    if not np.all(np.isfinite(x)):
        raise AudioRejected("音频包含非法采样值（NaN/Inf）", "audio_not_finite")

    if sample_rate != target_sr:
        n = max(1, int(round(len(x) * target_sr / sample_rate)))
        x = np.interp(np.linspace(0, len(x) - 1, n),
                      np.linspace(0, len(x) - 1, len(x)), x).astype(np.float32)
        sample_rate = target_sr

    info = WavInfo(sample_rate=sample_rate, channels=channels, bit_depth=bit_depth,
                   audio_format="pcm" if audio_format == 1 else "float",
                   frames=frames, duration=round(duration, 3), data_bytes=usable)
    return x.astype(np.float32), sample_rate, info


# --------------------------------------------------------------------------- 引擎接口


@dataclass(frozen=True)
class PitchFrame:
    midi: float | None
    confidence: float
    rms: float


class PitchAnalysisEngine(Protocol):
    name: str

    @property
    def version(self) -> str: ...

    def pitch(self, frame: np.ndarray, sr: int, fmin: float, fmax: float) -> tuple[float | None, float]: ...


class AutocorrelationEngine:
    """基线引擎：与历史 NumPy 实现同源，用于对照与回归。"""

    name = "autocorrelation"

    @property
    def version(self) -> str:
        return "numpy-ac-1.1.0"

    def pitch(self, frame: np.ndarray, sr: int, fmin: float, fmax: float):
        if float(np.sqrt(np.mean(frame ** 2))) < 1e-4:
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
            return None, max(0.0, conf)
        a, b, c = corr[lag - 1], corr[lag], corr[lag + 1]
        den = a - 2 * b + c
        shift = max(-0.5, min(0.5, 0.5 * (a - c) / den)) if abs(den) > 1e-12 else 0.0
        freq = sr / (lag + shift)
        return (float(freq), conf) if fmin <= freq <= fmax else (None, max(0.0, conf))


class YinEngine:
    """YIN（de Cheveigné & Kawahara, 2002）的 NumPy 实现，CMNDF + 抛物线插值。"""

    name = "yin"

    def __init__(self, threshold: float = 0.15):
        self.threshold = threshold

    @property
    def version(self) -> str:
        return "numpy-yin-1.1.0"

    def pitch(self, frame: np.ndarray, sr: int, fmin: float, fmax: float):
        # A shorter centered segment follows changes in sung pitch while keeping
        # the estimate centered on the same frame used for spectral analysis.
        length = min(len(frame), round(sr * 1024 / 22050))
        start = (len(frame) - length) // 2
        frame = frame[start:start + length]
        n = len(frame)
        tau_min = max(2, int(math.floor(sr / fmax)))
        tau_max = min(int(math.ceil(sr / fmin)), n // 2 - 1)
        if tau_max <= tau_min + 2:
            return None, 0.0

        w = n - tau_max
        if w <= 16:
            return None, 0.0
        x = frame.astype(np.float64)

        # d(tau) = E0 + E(tau) - 2R(tau)，全部用卷积/前缀和一次性算完
        energy = np.concatenate(([0.0], np.cumsum(x * x)))
        e0 = energy[w]
        taus = np.arange(tau_max + 1)
        e_tau = energy[taus + w] - energy[taus]
        r = np.correlate(x, x[:w], mode="valid")[:tau_max + 1]
        d = e0 + e_tau - 2.0 * r
        d[0] = 0.0
        d = np.maximum(d, 0.0)

        csum = np.cumsum(d[1:])
        cmnd = np.ones_like(d)
        with np.errstate(divide="ignore", invalid="ignore"):
            cmnd[1:] = np.where(csum > 1e-12, d[1:] * np.arange(1, len(d)) / csum, 1.0)

        search = cmnd[tau_min:tau_max + 1]
        below = np.where(search < self.threshold)[0]
        if below.size:
            # 取第一个低于阈值的候选，再下沉到该谷底
            tau = tau_min + int(below[0])
            while tau + 1 <= tau_max and cmnd[tau + 1] < cmnd[tau]:
                tau += 1
        else:
            tau = tau_min + int(np.argmin(search))
            if cmnd[tau] > 0.6:
                return None, float(max(0.0, 1.0 - cmnd[tau]))

        if tau <= 0 or tau >= len(cmnd) - 1:
            return None, 0.0
        a, b, c = cmnd[tau - 1], cmnd[tau], cmnd[tau + 1]
        den = a - 2 * b + c
        shift = max(-0.5, min(0.5, 0.5 * (a - c) / den)) if abs(den) > 1e-12 else 0.0
        freq = sr / (tau + shift)
        conf = float(max(0.0, min(1.0, 1.0 - b)))
        if not (fmin <= freq <= fmax) or not math.isfinite(freq):
            return None, conf
        return float(freq), conf


ENGINES: dict[str, type[PitchAnalysisEngine]] = {
    "autocorrelation": AutocorrelationEngine,
    "yin": YinEngine,
}


def get_engine(name: str = "yin") -> PitchAnalysisEngine:
    cls = ENGINES.get(name)
    if cls is None:
        raise ValueError(f"未知音高引擎：{name}")
    return cls()


# --------------------------------------------------------------------------- 分析


def _frame_metrics(x: np.ndarray, sr: int, win: int, hop: int,
                   engine: PitchAnalysisEngine, fmin: float, fmax: float,
                   rms_floor: float) -> list[PitchFrame]:
    frames: list[PitchFrame] = []
    for start in range(0, len(x) - win + 1, hop):
        frame = x[start:start + win]
        rms = float(np.sqrt(np.mean(frame ** 2)))
        if rms < rms_floor:
            frames.append(PitchFrame(None, 0.0, rms))
            continue
        freq, conf = engine.pitch(frame, sr, fmin, fmax)
        midi = freq_to_midi(freq) if freq else None
        if midi is not None and not (36.0 <= midi <= 100.0):
            midi = None
        frames.append(PitchFrame(midi, float(conf), rms))
    return frames


def _segments(midis: list[float | None], gap: int = 3) -> list[list[float]]:
    out: list[list[float]] = []
    cur: list[float] = []
    missing = 0
    for m in midis:
        if m is None:
            if cur:
                missing += 1
                if missing > gap:
                    out.append(cur)
                    cur, missing = [], 0
            continue
        missing = 0
        cur.append(m)
    if cur:
        out.append(cur)
    return out


def _spectral_features(x: np.ndarray, sr: int, win: int, voiced_idx: list[int],
                       hop: int, f0s: list[float] | None = None,
                       limit: int = 60) -> dict:
    """在有效发声帧上测量谱质心、平坦度、低频能量比与谐波结构。

    - fundamental_ratio：基频附近能量占全谱比例。
    - offharmonic_peak_ratio：显著谱峰中不落在检出基频整数倍附近的比例。
    - harmonicity：谐波带能量占比，作为实测特征输出，不作为硬拒绝阈值。
    分子分母统一使用 8192 点 FFT，避免量纲不一致。
    """
    empty = {"centroid_hz": None, "flatness": None, "low_energy_ratio": None,
             "harmonicity": None, "fundamental_ratio": None,
             "offharmonic_peak_ratio": None}
    if not voiced_idx:
        return empty
    step = max(1, len(voiced_idx) // limit)
    idx = voiced_idx[::step][:limit]
    f0_sample = f0s[::step][:limit] if f0s else []
    cents, flats, lows, harms, funds, offs = [], [], [], [], [], []
    freqs = np.fft.rfftfreq(win, d=1.0 / sr)
    nfft = 8192
    pfreqs = np.fft.rfftfreq(nfft, d=1.0 / sr)
    for pos, i in enumerate(idx):
        frame = x[i * hop:i * hop + win]
        if len(frame) < win:
            continue
        tapered = frame * np.hanning(win)
        mag = np.abs(np.fft.rfft(tapered))
        power = mag ** 2 + 1e-12
        total = float(np.sum(power))
        cents.append(float(np.sum(freqs * power) / total))
        flats.append(float(np.exp(np.mean(np.log(power))) / np.mean(power)))
        lows.append(float(np.sum(power[freqs < 900]) / total))

        spec8 = np.abs(np.fft.rfft(tapered, n=nfft)) ** 2
        total8 = float(np.sum(spec8)) + 1e-12
        f0 = f0_sample[pos] if pos < len(f0_sample) else None
        if not f0 or f0 <= 0:
            body = spec8[1:-1]
            peaks = np.where((body > spec8[:-2]) & (body >= spec8[2:]) &
                             (body > float(np.max(spec8)) * 0.08))[0] + 1
            cand = pfreqs[peaks]
            cand = cand[cand >= 60.0]
            f0 = float(cand[0]) if cand.size else None
        if not f0 or f0 <= 0:
            continue
        harm = 0.0
        for k in range(1, 16):
            fk = f0 * k
            if fk >= sr / 2:
                break
            band = spec8[(pfreqs >= fk * 0.97) & (pfreqs <= fk * 1.03)]
            if band.size:
                harm += float(np.sum(band))
        harms.append(min(1.0, harm / total8))
        funds.append(float(np.sum(spec8[(pfreqs >= f0 * 0.97) & (pfreqs <= f0 * 1.03)])) / total8)

        body = spec8[1:-1]
        pk = np.where((body > spec8[:-2]) & (body >= spec8[2:]) &
                      (body > float(np.max(spec8)) * 0.05))[0] + 1
        fq = pfreqs[pk]
        off = sum(1 for f in fq
                  if not any(abs(f - f0 * k) < max(3.0, f0 * k * 0.03)
                            for k in range(1, 13)))
        offs.append(off / fq.size if fq.size else 0.0)
    if not cents:
        return empty
    return {
        "centroid_hz": round(float(np.mean(cents)), 1),
        "flatness": round(float(np.mean(flats)), 3),
        "low_energy_ratio": round(float(np.mean(lows)), 3),
        "harmonicity": round(float(np.mean(harms)), 3) if harms else None,
        "fundamental_ratio": round(float(np.mean(funds)), 4) if funds else None,
        "offharmonic_peak_ratio": round(float(np.mean(offs)), 3) if offs else None,
    }


def _has_consistent_harmonics(x: np.ndarray, sr: int, win: int, hop: int,
                              voiced_idx: list[int], f0s: list[float]) -> bool:
    """Check for low-order partials and energy aligned with the measured pitch."""
    nfft = 8192
    frequencies = np.fft.rfftfreq(nfft, d=1.0 / sr)
    window = np.hanning(win)
    indices = np.linspace(0, len(voiced_idx) - 1, min(60, len(voiced_idx)), dtype=int)
    coherent = 0
    for position in indices:
        start = voiced_idx[position] * hop
        f0 = f0s[position]
        power = np.abs(np.fft.rfft(x[start:start + win] * window, n=nfft)) ** 2
        body = power[1:-1]
        peaks = np.flatnonzero((body > power[:-2]) & (body >= power[2:])) + 1
        strongest = float(power.max())
        low_harmonics = np.min(np.abs(frequencies[peaks, None] - f0 * np.array([2, 3])), axis=1)
        if not np.any((low_harmonics <= 12.0) & (power[peaks] >= 0.04 * strongest)):
            continue
        significant = peaks[(frequencies[peaks] >= 65) & (frequencies[peaks] <= 1900)
                            & (power[peaks] > 0.05 * strongest)]
        if significant.size < 2:
            continue
        peak_frequencies = frequencies[significant]
        harmonic_order = np.maximum(1, np.rint(peak_frequencies / f0))
        distance = np.abs(peak_frequencies - f0 * harmonic_order)
        aligned = distance <= np.maximum(12.0, peak_frequencies * 0.025)
        if power[significant[aligned]].sum() >= 0.90 * power[significant].sum():
            coherent += 1
    return coherent >= 0.60 * len(indices)


def analyze_signal(x: np.ndarray, sr: int, info: WavInfo | dict | None = None,
                   engine: PitchAnalysisEngine | None = None,
                   limits: AudioLimits | None = None,
                   measurement_source: str = "uploaded_audio") -> dict:
    limits = limits or AudioLimits()
    engine = engine or get_engine("yin")
    win, hop = 2048, 512
    if len(x) < win:
        raise AudioRejected("音频有效长度不足，无法分析", "audio_too_short")

    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    clipping_ratio = float(np.mean(np.abs(x) > 0.985))
    if peak < 1e-4:
        raise AudioRejected("音频接近静音，未检测到有效人声", "audio_silent")

    frame_rms = np.array([float(np.sqrt(np.mean(x[i:i + win] ** 2)))
                          for i in range(0, len(x) - win + 1, hop)] + [0.0])
    noise_floor = float(np.percentile(frame_rms, 10)) if frame_rms.size else 0.0
    median_rms = float(np.percentile(frame_rms, 50)) if frame_rms.size else 0.0
    # 底噪估计必须防止"整段都是人声"时把发声帧全部判成噪声：
    # 自适应门限同时受中位能量约束。
    rms_floor = max(0.006, min(noise_floor * 1.8, median_rms * 0.30))

    frames = _frame_metrics(x, sr, win, hop, engine, 65.0, 1100.0, rms_floor)
    voiced_idx = [i for i, f in enumerate(frames) if f.midi is not None]
    active_idx = [i for i, f in enumerate(frames) if f.rms >= rms_floor]
    total = max(1, len(frames))
    voiced_ratio = len(voiced_idx) / max(1, len(active_idx)) if active_idx else 0.0
    silence_ratio = 1.0 - len(active_idx) / total

    confs = [frames[i].confidence for i in voiced_idx]
    mean_conf = float(np.mean(confs)) if confs else 0.0

    signal_power = float(np.mean([frames[i].rms ** 2 for i in active_idx])) if active_idx else 0.0
    # 只有在确实存在静音段时才估计信噪比；整段连续发声无法从信号自身得到可靠噪声底。
    quiet_idx = [i for i, f in enumerate(frames) if f.rms < max(0.006, median_rms * 0.25)]
    snr_db = None
    if len(quiet_idx) >= max(3, int(0.05 * total)):
        noise_power = max(float(np.mean([frames[i].rms ** 2 for i in quiet_idx])), 1e-12)
        snr_db = round(10.0 * math.log10(max(signal_power, 1e-12) / noise_power), 1)

    # 频谱特征先算，用于识别噪声/复调音乐；这些指标本身也是实测输出
    f0s = [440.0 * (2.0 ** ((frames[i].midi - 69.0) / 12.0)) for i in voiced_idx]
    spec = _spectral_features(x, sr, win, voiced_idx, hop, f0s)

    if clipping_ratio > 0.08:
        raise AudioRejected("音频削波严重，请降低录音音量后重试", "audio_clipped",
                            {"clipping_ratio": round(clipping_ratio, 3)})
    if len(voiced_idx) < 8 or voiced_ratio < 0.25:
        raise AudioRejected(
            "未检测到足够的有效人声（可能是静音、环境噪声或纯音乐），请上传清唱/哼唱",
            "insufficient_voice",
            {"voiced_frames": len(voiced_idx), "voiced_ratio": round(voiced_ratio, 3)},
        )
    if snr_db is not None and snr_db < 4.0:
        raise AudioRejected("环境噪声过大，请在安静环境下重新录制", "too_noisy", {"snr_db": snr_db})
    if spec["flatness"] is not None and spec["flatness"] > 0.45:
        raise AudioRejected("音频近似宽带噪声，未检测到稳定人声基频", "audio_noise_like",
                            {"spectral_flatness": spec["flatness"]})
    weak_fundamental = spec["fundamental_ratio"] is not None and spec["fundamental_ratio"] < 0.02
    many_offharmonic_peaks = (spec["offharmonic_peak_ratio"] is not None
                             and spec["offharmonic_peak_ratio"] > 0.42)
    # A weak fundamental and a high count of off-harmonic peaks also occur in solo singing.
    # Confirm that the measured pitch lacks harmonic support before using either rejection signal.
    if (weak_fundamental or many_offharmonic_peaks) and not _has_consistent_harmonics(
        x, sr, win, hop, voiced_idx, f0s
    ):
        raise AudioRejected(
            "未检测到足够清晰的单声部基频，可能包含复调或伴奏，请尝试清晰的单声部清唱",
            "polyphonic_audio",
            {"fundamental_ratio": spec["fundamental_ratio"],
             "offharmonic_peak_ratio": spec["offharmonic_peak_ratio"]},
        )
    if mean_conf < 0.45:
        raise AudioRejected("基频检测置信度过低，请靠近麦克风清晰演唱", "low_confidence",
                            {"mean_confidence": round(mean_conf, 3)})

    pitches = np.array([frames[i].midi for i in voiced_idx], dtype=np.float64)
    lo = float(np.percentile(pitches, 5))
    hi = float(np.percentile(pitches, 95))
    med = float(np.median(pitches))

    # 音准偏差：只在连续发声段内计算相对该段中位音高的偏离，
    # 不把旋律本身的音程变化当成"音准不稳"。
    devs, seg_count = [], 0
    for seg in _segments([f.midi for f in frames]):
        if len(seg) < 8:
            continue
        seg_arr = np.array(seg)
        dev_cents = np.abs(seg_arr - np.median(seg_arr)) * 100.0
        devs.append(float(np.mean(dev_cents)))
        seg_count += 1
    pitch_deviation = ({"mean_cents": round(float(np.mean(devs)), 1), "segments": seg_count}
                       if devs else None)

    comfort_lo = float(np.percentile(pitches, 25))
    comfort_hi = float(np.percentile(pitches, 75))

    brightness = (round(float(np.clip(spec["centroid_hz"] / 3000.0, 0.0, 1.0)), 3)
                  if spec["centroid_hz"] is not None else None)

    reliability = None
    if voiced_idx:
        reliability = round(float(np.clip(
            0.45 * voiced_ratio + 0.40 * mean_conf + 0.15 * min(1.0, len(x) / (sr * 15)),
            0.0, 1.0)), 3)

    if voiced_ratio >= 0.65 and mean_conf >= 0.7 and (snr_db is None or snr_db >= 15):
        grade = "good"
    elif voiced_ratio >= 0.4 and (snr_db is None or snr_db >= 8):
        grade = "fair"
    else:
        grade = "poor"

    info_dict = asdict(info) if isinstance(info, WavInfo) else (info or {})
    return {
        "analysis_version": UPLOAD_ANALYSIS_VERSION,
        "algorithm_version": engine.version,
        "algorithm_name": engine.name,
        "measurement_source": measurement_source,
        "measured_at": _iso_now(),
        "assessed_at": _iso_now(),
        "min_midi": round(lo, 2),
        "max_midi": round(hi, 2),
        "min_note": midi_to_name(lo),
        "max_note": midi_to_name(hi),
        "span_semitones": round(hi - lo, 2),
        "median_midi": round(med, 2),
        "comfortable_range": {
            "min_midi": round(comfort_lo, 2), "max_midi": round(comfort_hi, 2),
            "min_note": midi_to_name(comfort_lo), "max_note": midi_to_name(comfort_hi),
            "method": "p25-p75",
        },
        "voiced_ratio": round(voiced_ratio, 3),
        "audio_quality": {
            "grade": grade,
            "voiced_ratio": round(voiced_ratio, 3),
            "silence_ratio": round(silence_ratio, 3),
            "clipping_ratio": round(clipping_ratio, 4),
            "snr_db": snr_db,
            "mean_confidence": round(mean_conf, 3),
            "duration": info_dict.get("duration"),
            "sample_rate": info_dict.get("sample_rate", sr),
            "channels": info_dict.get("channels"),
            "bit_depth": info_dict.get("bit_depth"),
        },
        "brightness": brightness,
        "timbre": {
            "spectral_centroid_hz": spec["centroid_hz"],
            "spectral_flatness": spec["flatness"],
            "harmonicity": spec["harmonicity"],
            "fundamental_ratio": spec["fundamental_ratio"],
            "offharmonic_peak_ratio": spec["offharmonic_peak_ratio"],
            "low_energy_ratio": spec["low_energy_ratio"],
        },
        "pitch_deviation": pitch_deviation,
        # 自由演唱没有目标音高，不能生成音准准确度；实测无则返回 null
        "pitch_accuracy": None,
        "target_stability": None,
        "analysis_reliability": reliability,
        "register_descriptor": register_descriptor(med),
        # 兼容旧字段：语义已改为中性音区描述
        "voice_type": register_descriptor(med),
        "confidence": round(mean_conf, 3),
        "sample_count": len(voiced_idx),
        "duration": info_dict.get("duration", round(len(x) / sr, 2)),
    }


def analyze_bytes(data: bytes, engine: PitchAnalysisEngine | None = None,
                  limits: AudioLimits | None = None,
                  measurement_source: str = "uploaded_audio") -> dict:
    x, sr, info = parse_wav(data, limits)
    features = analyze_signal(x, sr, info, engine, limits, measurement_source)
    features["wav"] = info.as_dict()
    return features


# --------------------------------------------------------------------------- 人工自评


def analyze_manual(notes: list[float], label: str | None = None) -> dict:
    """人工自评：用户自报能唱的音高，只做区间统计，不产生任何声学测量值。"""
    values = sorted(float(n) for n in notes)
    if len(values) < 2:
        raise AudioRejected("至少选择 2 个可稳定演唱的音高", "range_too_few_notes")
    lo, hi = values[0], values[-1]
    med = float(np.median(values))
    return {
        "analysis_version": ANALYSIS_VERSION,
        "algorithm_version": None,
        "algorithm_name": None,
        "measurement_source": "manual_assessment",
        "measured_at": None,
        "assessed_at": _iso_now(),
        "min_midi": round(lo, 2),
        "max_midi": round(hi, 2),
        "min_note": midi_to_name(lo),
        "max_note": midi_to_name(hi),
        "span_semitones": round(hi - lo, 2),
        "median_midi": round(med, 2),
        "comfortable_range": None,
        "voiced_ratio": None,
        "audio_quality": {"kind": "self_reported", "grade": None},
        "brightness": None,
        "timbre": None,
        "pitch_deviation": None,
        "pitch_accuracy": None,
        "target_stability": None,
        "analysis_reliability": None,
        "register_descriptor": register_descriptor(med),
        "voice_type": register_descriptor(med),
        "confidence": None,
        "sample_count": len(values),
        "duration": None,
        "assessment_label": label or "manual_assessment",
    }


def analyze_live_test(hits: list[dict], engine_version: str | None,
                      config: dict | None = None) -> dict:
    """智能检测：客户端逐音高上报测量值，服务端做阈值过滤与聚合。

    只接受实际带置信度/持续时间的测量，阈值来自配置，未测量的指标保持 None。
    """
    cfg = {"min_confidence": 0.6, "min_duration": 0.25, "deviation_tolerance_cents": 50,
           "max_deviation_cents": 60}
    cfg.update(config or {})
    accepted, rejected = [], []
    for raw in hits:
        h = raw.model_dump() if hasattr(raw, "model_dump") else dict(raw)
        conf = float(h.get("confidence") or 0.0)
        dur = float(h.get("duration") or 0.0)
        ok = conf >= cfg["min_confidence"] and dur >= cfg["min_duration"]
        (accepted if ok else rejected).append(h)

    if len(accepted) < 2:
        raise AudioRejected(
            "有效发声不足：至少需要 2 个达到置信度与持续时间阈值的音高",
            "live_test_insufficient",
            {"accepted": len(accepted), "rejected": len(rejected),
             "min_confidence": cfg["min_confidence"], "min_duration": cfg["min_duration"]},
        )

    midis = sorted(float(h["midi"]) for h in accepted)
    lo, hi = midis[0], midis[-1]
    med = float(np.median(midis))
    devs = [abs(float(h["deviation_cents"])) for h in accepted if h.get("deviation_cents") is not None]
    confs = [float(h["confidence"]) for h in accepted]
    durs = [float(h["duration"]) for h in accepted]
    in_tune = sum(1 for d in devs if d <= cfg["deviation_tolerance_cents"])
    stability = round(in_tune / len(devs), 3) if devs else None

    comfort = sorted(midis)
    if len(comfort) >= 4:
        c_lo = float(np.percentile(comfort, 25))
        c_hi = float(np.percentile(comfort, 75))
    else:
        c_lo, c_hi = lo, hi

    return {
        "analysis_version": ANALYSIS_VERSION,
        "algorithm_version": engine_version or "unknown-client-engine",
        "algorithm_name": "client-yin-worklet",
        "measurement_source": "live_pitch_test",
        "measured_at": _iso_now(),
        "assessed_at": _iso_now(),
        "min_midi": round(lo, 2),
        "max_midi": round(hi, 2),
        "min_note": midi_to_name(lo),
        "max_note": midi_to_name(hi),
        "span_semitones": round(hi - lo, 2),
        "median_midi": round(med, 2),
        "comfortable_range": {
            "min_midi": round(c_lo, 2), "max_midi": round(c_hi, 2),
            "min_note": midi_to_name(c_lo), "max_note": midi_to_name(c_hi),
            "method": "accepted-notes-p25-p75" if len(comfort) >= 4 else "accepted-notes-range",
        },
        "voiced_ratio": None,
        "audio_quality": {
            "kind": "live_measurement",
            "grade": "good" if (stability or 0) >= 0.8 else "fair",
            "accepted_notes": len(accepted),
            "rejected_notes": len(rejected),
            "mean_confidence": round(float(np.mean(confs)), 3),
            "mean_duration": round(float(np.mean(durs)), 2),
        },
        "brightness": None,
        "timbre": None,
        "pitch_deviation": ({"mean_cents": round(float(np.mean(devs)), 1),
                             "segments": len(devs)} if devs else None),
        "pitch_accuracy": None,
        "target_stability": stability,
        "analysis_reliability": round(
            float(np.clip(0.5 * float(np.mean(confs)) + 0.5 * (stability if stability is not None else 0.5), 0, 1)), 3),
        "register_descriptor": register_descriptor(med),
        "voice_type": register_descriptor(med),
        "confidence": round(float(np.mean(confs)), 3),
        "sample_count": len(accepted),
        "duration": round(float(np.sum(durs)), 2),
        "thresholds": cfg,
    }
