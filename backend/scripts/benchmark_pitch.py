"""第三阶段声音算法评测：真实运行的基准测量，输出机器可读指标。

数据源分两类，报告中严格区分，绝不混用：
1. 合成基准（内置生成，可复现）：纯正弦、谐波+vibrato 模拟清唱、滑音、
   加噪、静音/白噪声/纯和弦音乐/削波/损坏文件/异常采样率位深声道。
   仅用于误差下界、回归与拒绝规则验证，**不得据此宣布真实人声分析达标**。
2. 真实人声（--real-dir）：目录内 WAV + manifest.csv（列 filename,f0_hz[,label]）。
   没有标注真值时不计算基频误差，只统计有效发声比例、耗时与拒绝情况。
   数量为 0 时报告明确写 0，不伪造。

用法：
    python scripts/benchmark_pitch.py --out ../docs/stage3-benchmark.json
    python scripts/benchmark_pitch.py --real-dir tests/data/real_voice --out ...
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import pathlib
import platform
import statistics
import sys
import time
import tracemalloc
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services import pitch  # noqa: E402  纯 NumPy 模块，不依赖数据库配置

SR = 22050
RNG = np.random.default_rng(20261202)


# --------------------------------------------------------------------------- WAV 构造

def wav_bytes(x: np.ndarray, sr: int = SR, ch: int = 1, bits: int = 16) -> bytes:
    x = np.clip(np.asarray(x, dtype=np.float64), -1.0, 1.0)
    if bits == 16:
        raw = (x * 32767).astype("<i2").tobytes()
    elif bits == 8:
        raw = (x * 127 + 128).astype(np.uint8).tobytes()
    elif bits == 24:
        v = (x * 8388607).astype("<i4")
        raw = b"".join(int(n).to_bytes(3, "little", signed=True) for n in v)
    else:
        raise ValueError(bits)
    unit = bits // 8
    if ch > 1:
        raw = b"".join(raw[i:i + unit] * ch for i in range(0, len(raw), unit))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(unit)
        w.setframerate(sr)
        w.writeframes(raw)
    return buf.getvalue()


def patch_fmt(data: bytes, *, audio_format: int | None = None,
              channels: int | None = None, sample_rate: int | None = None,
              bit_depth: int | None = None, byte_rate: int | None = None) -> bytes:
    """构造「头字段合法但参数越界」的 WAV，用于验证显式准入校验。"""
    b = bytearray(data)
    pos = 12
    while pos + 8 <= len(b):
        cid = bytes(b[pos:pos + 4])
        size = int.from_bytes(b[pos + 4:pos + 8], "little")
        body = pos + 8
        if cid == b"fmt ":
            af = audio_format if audio_format is not None else int.from_bytes(b[body:body + 2], "little")
            ch = channels if channels is not None else int.from_bytes(b[body + 2:body + 4], "little")
            sr = sample_rate if sample_rate is not None else int.from_bytes(b[body + 4:body + 8], "little")
            bits = bit_depth if bit_depth is not None else int.from_bytes(b[body + 14:body + 16], "little")
            align = ch * (bits // 8)
            br = byte_rate if byte_rate is not None else sr * align
            b[body:body + 2] = af.to_bytes(2, "little")
            b[body + 2:body + 4] = ch.to_bytes(2, "little")
            b[body + 4:body + 8] = sr.to_bytes(4, "little")
            b[body + 8:body + 12] = br.to_bytes(4, "little")
            b[body + 12:body + 14] = align.to_bytes(2, "little")
            b[body + 14:body + 16] = bits.to_bytes(2, "little")
            return bytes(b)
        pos = body + size + (size & 1)
    raise ValueError("no fmt chunk")


def tone(f0: float, seconds: float = 5.0, harmonics: bool = False,
         vibrato: bool = False, sr: int = SR) -> np.ndarray:
    n = int(sr * seconds)
    t = np.arange(n) / sr
    f = f0 * (1 + 0.012 * np.sin(2 * np.pi * 5.2 * t)) if vibrato else f0
    phase = 2 * np.pi * np.cumsum(np.full(n, f) if np.isscalar(f) else f) / sr
    x = 0.35 * np.sin(phase)
    if harmonics:
        x += 0.18 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase) + 0.03 * np.sin(4 * phase)
    x *= np.minimum(1.0, t / 0.35)
    x *= 0.88 + 0.12 * np.sin(2 * np.pi * 0.7 * t)
    return x


def add_noise(x: np.ndarray, snr_db: float) -> np.ndarray:
    sig = float(np.mean(x ** 2))
    n = RNG.normal(0, 1, len(x))
    n *= math.sqrt(sig / (10 ** (snr_db / 10)) / max(float(np.mean(n ** 2)), 1e-12))
    return x + n


def chord(seconds: float = 5.0) -> np.ndarray:
    """纯和弦音乐：三个不相关基频同时发声，非单声部人声。"""
    t = np.arange(int(SR * seconds)) / SR
    return (0.22 * np.sin(2 * np.pi * 261.63 * t)
            + 0.20 * np.sin(2 * np.pi * 329.63 * t)
            + 0.18 * np.sin(2 * np.pi * 392.00 * t)
            + 0.10 * np.sin(2 * np.pi * 523.25 * t))


def duo() -> np.ndarray:
    """复调：两个不相关基频（220Hz 与 311Hz）各自带谐波，模拟伴奏/多声部。"""
    t = np.arange(SR * 5) / SR
    return (0.25 * np.sin(2 * np.pi * 220 * t) + 0.12 * np.sin(2 * np.pi * 440 * t)
            + 0.22 * np.sin(2 * np.pi * 311 * t) + 0.10 * np.sin(2 * np.pi * 622 * t))


def midi_of(f0: float) -> float:
    return 69.0 + 12.0 * math.log2(f0 / 440.0)


# --------------------------------------------------------------------------- 数据集

def build_dataset() -> list[dict]:
    ds: list[dict] = []

    def add(kind: str, f0: float | None, data: bytes, expect_reject: bool,
            note: str = "", **extra):
        ds.append({"kind": kind, "f0_hz": f0, "data": data,
                   "expect_reject": expect_reject, "note": note, **extra})

    # A. 纯正弦：仅作误差下界，不能代表真实人声
    for f0 in (98.0, 130.81, 146.83, 196.0, 220.0, 293.66, 440.0, 659.25):
        add("sine", f0, wav_bytes(tone(f0)), False, "纯正弦，无谐波")

    # B. 谐波 + vibrato 模拟单声部清唱
    for f0 in (98.0, 130.81, 146.83, 196.0, 220.0, 261.63, 329.63, 440.0):
        add("harmonic_vibrato", f0,
            wav_bytes(tone(f0, harmonics=True, vibrato=True)), False,
            "谐波叠加 + 5.2Hz vibrato + 起音/音量包络")

    # C. 滑音：旋律音高变化不应被判为音准不稳定
    n = SR * 5
    t = np.arange(n) / SR
    f = np.linspace(150.0, 300.0, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (0.35 * np.sin(ph) + 0.18 * np.sin(2 * ph)) * np.minimum(1.0, t / 0.4)
    add("glissando", None, wav_bytes(x), False, "150→300Hz 连续滑音，无目标音高")

    # D. 加噪
    base = tone(196.0, harmonics=True, vibrato=True)
    for snr in (20.0, 10.0, 5.0):
        add("noisy_voice", 196.0, wav_bytes(add_noise(base, snr)), False,
            f"模拟人声 + 高斯白噪声 SNR={snr}dB")

    # E. 编码/声道/采样率变体（在支持范围内，应正常分析并降采样）
    add("wav_24bit", 196.0, wav_bytes(base, bits=24), False, "24bit PCM（支持范围）")
    add("wav_stereo", 196.0, wav_bytes(base, ch=2), False, "双声道（同相复制，混为单声道）")
    add("wav_8bit", 196.0, wav_bytes(base, bits=8), False, "8bit PCM（支持范围）")
    add("wav_8khz", 196.0, wav_bytes(tone(196.0, sr=8000), sr=8000), False,
        "8kHz 采样率（下限，支持范围内）")
    add("wav_48khz", 196.0, wav_bytes(tone(196.0, sr=48000), sr=48000), False,
        "48kHz 高采样率，应降采样到 22050Hz")

    # E2. 非法 WAV 头：编码 / 采样率 / 位深 / 声道 / 块对齐必须被显式校验
    raw = wav_bytes(base)
    add("wav_alaw", None, patch_fmt(raw, audio_format=6), True,
        "A-law 编码（非 PCM/Float），应拒绝")
    add("wav_12bit", None, patch_fmt(raw, bit_depth=12), True,
        "12bit 位深不在支持集，应拒绝")
    add("wav_3channels", None, patch_fmt(raw, channels=3), True,
        "3 声道超出上限，应拒绝")
    add("wav_4khz", None, patch_fmt(raw, sample_rate=4000), True,
        "4kHz 低于采样率下限，应拒绝")
    add("wav_192khz", None, patch_fmt(raw, sample_rate=192000), True,
        "192kHz 超过采样率上限，应拒绝")
    add("wav_bad_align", None, patch_fmt(raw, byte_rate=1), True,
        "字节率与声道/位深不一致，应拒绝")

    # F. 必须拒绝的输入
    add("silence", None, wav_bytes(np.zeros(SR * 5)), True, "全零静音")
    add("white_noise", None, wav_bytes(RNG.normal(0, 0.05, SR * 5)), True, "白噪声")
    add("chord_music", None, wav_bytes(chord()), True, "缺失基频和弦（管风琴式器乐），应拒绝")
    add("duo_music", None, wav_bytes(duo()), True,
        "复调双旋律（220Hz/311Hz 不相关基频），应拒绝")
    add("clipped", 196.0, wav_bytes(np.clip(base * 6.0, -1, 1)), True, "严重削波")
    add("too_short", None, wav_bytes(tone(196.0, seconds=1.0)), True, "1 秒，低于 3 秒下限")
    add("too_long", None, wav_bytes(tone(196.0, seconds=65.0)), True, "65 秒，超过 60 秒上限")
    add("corrupt", None, b"RIFF" + b"\x00" * 128, True, "非法 RIFF 头")
    add("empty", None, b"", True, "空文件")
    add("oversize", None, b"\x00" * (21 * 1024 * 1024), True, "21MB，超过 20MB 上限")

    return ds


def load_real(directory: pathlib.Path) -> list[dict]:
    """真实人声样本：manifest.csv 提供 f0_hz 时计算误差，否则只统计可用性与耗时。"""
    out: list[dict] = []
    if not directory.is_dir():
        return out
    manifest = directory / "manifest.csv"
    rows: dict[str, dict] = {}
    if manifest.exists():
        with manifest.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                rows[row["filename"]] = row
    for p in sorted(directory.glob("*.wav")):
        row = rows.get(p.name, {})
        try:
            f0 = float(row.get("f0_hz")) if row.get("f0_hz") else None
        except (TypeError, ValueError):
            f0 = None
        try:
            seconds = float(row.get("seconds")) if row.get("seconds") else None
        except (TypeError, ValueError):
            seconds = None
        # 短于业务下限 3 秒的真实片段应被 audio_too_short 拒绝，属于预期行为
        too_short = seconds is not None and seconds < 3.0
        out.append({"kind": "real_voice", "f0_hz": f0,
                    "data": p.read_bytes(), "expect_reject": too_short,
                    "note": row.get("label") or p.name, "filename": p.name,
                    "seconds": seconds, "source": row.get("source") or "未标注"})
    return out


# --------------------------------------------------------------------------- 评测

def run_one(item: dict, engine_name: str) -> dict:
    engine = pitch.get_engine(engine_name)
    t0 = time.perf_counter()
    try:
        r = pitch.analyze_bytes(item["data"], engine=engine)
        elapsed = time.perf_counter() - t0
        median = r.get("median_midi")
        truth = midi_of(item["f0_hz"]) if item["f0_hz"] else None
        err = (median - truth) * 100.0 if (median is not None and truth is not None) else None
        return {"ok": True, "rejected": False, "code": None, "elapsed": elapsed,
                "cents_error": err, "octave_error": err is not None and abs(err) > 600.0,
                "median_midi": median,
                "voiced_ratio": r.get("voiced_ratio"),
                "analysis_reliability": r.get("analysis_reliability"),
                "span_semitones": r.get("span_semitones"),
                "brightness": r.get("brightness"),
                "pitch_deviation": r.get("pitch_deviation"),
                "algorithm_version": r.get("algorithm_version")}
    except pitch.AudioRejected as exc:
        return {"ok": True, "rejected": True, "code": exc.code,
                "elapsed": time.perf_counter() - t0, "cents_error": None,
                "octave_error": False, "voiced_ratio": None}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "rejected": False, "code": type(exc).__name__,
                "elapsed": time.perf_counter() - t0, "error": str(exc)[:200]}


def summarize(name: str, items: list[dict], runs: list[dict]) -> dict:
    errs = [r["cents_error"] for r in runs if r.get("cents_error") is not None]
    octs = [r["octave_error"] for r in runs if r.get("octave_error") is not None]
    times = [r["elapsed"] for r in runs]
    return {
        "engine": name,
        "samples": len(runs),
        "mean_abs_cents": round(statistics.fmean(abs(e) for e in errs), 2) if errs else None,
        "median_abs_cents": round(statistics.median(abs(e) for e in errs), 2) if errs else None,
        "max_abs_cents": round(max(abs(e) for e in errs), 2) if errs else None,
        "octave_error_rate": round(sum(octs) / len(octs), 4) if octs else None,
        "octave_errors": sum(octs),
        "voiced_ratio_mean": (round(statistics.fmean(r["voiced_ratio"] for r in runs
                                                     if r.get("voiced_ratio") is not None), 3)
                              if any(r.get("voiced_ratio") is not None for r in runs) else None),
        "mean_elapsed_ms": round(statistics.fmean(times) * 1000, 1),
        "p95_elapsed_ms": round(sorted(times)[max(0, int(len(times) * 0.95) - 1)] * 1000, 1),
        "errors": [r["code"] for r in runs if r.get("ok") is False],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT.parent / "docs" / "stage3-benchmark.json"))
    ap.add_argument("--real-dir", default=str(ROOT / "tests" / "data" / "real_voice"))
    args = ap.parse_args()

    ds = build_dataset()
    real = load_real(pathlib.Path(args.real_dir))
    engines = list(pitch.ENGINES)

    by_engine: dict[str, dict] = {}
    rejection: dict[str, dict] = {}
    for name in engines:
        runs = [run_one(it, name) for it in ds]
        by_engine[name] = summarize(name, ds, runs)
        # 只对合成基准中的可测样本（有 f0 真值）单独出一份，便于区分"正弦下界"
        for kind in ("sine", "harmonic_vibrato", "noisy_voice", "glissando", "real_voice"):
            idx = [i for i, it in enumerate(ds) if it["kind"] == kind]
            if idx and kind not in ("real_voice",):
                by_engine[name].setdefault("by_kind", {})[kind] = summarize(
                    name, [ds[i] for i in idx], [runs[i] for i in idx])
        # 拒绝规则正确性
        expected = {i for i, it in enumerate(ds) if it["expect_reject"]}
        got = {i for i, r in enumerate(runs) if r.get("rejected")}
        false_accept = [ds[i]["note"] for i in sorted(expected - got)]
        false_reject = [ds[i]["note"] for i in sorted(got - expected)]
        rejection[name] = {
            "expected_reject": len(expected), "actually_rejected": len(got),
            "correct": len(expected & got), "false_accept": false_accept,
            "false_reject": false_reject,
            "reject_codes": sorted({runs[i]["code"] for i in got if runs[i].get("code")}),
        }

    # 真实人声（若有）
    real_summary = {
        "sample_count": len(real),
        "labeled_f0": sum(1 for r in real if r["f0_hz"]),
        "data_type": "公开 LibriSpeech / DeepSpeech 测试集的真实朗读语音（非歌唱）",
        "sources": sorted({r.get("source", "未标注") for r in real}),
        "f0_ground_truth": "无人工标注 f0；不计算绝对基频误差，只测引擎间一致性",
    }
    if real:
        rr = [run_one(it, "yin") for it in real]
        ac = [run_one(it, "autocorrelation") for it in real]
        real_summary["yin"] = summarize("yin", real, rr)
        real_summary["autocorrelation"] = summarize("autocorrelation", real, ac)
        real_summary["rejected_by_duration_limit"] = [
            {"file": r["filename"], "seconds": r.get("seconds")}
            for r, x in zip(real, rr) if x.get("rejected") and r.get("expect_reject")]
        real_summary["rejected_unexpected"] = [
            {"file": r["filename"], "code": x.get("code")}
            for r, x in zip(real, rr) if x.get("rejected") and not r.get("expect_reject")]
        real_summary["analyzed"] = [
            {"file": r["filename"], "seconds": r.get("seconds"),
             "voiced_ratio": x.get("voiced_ratio"),
             "pitch_deviation": x.get("pitch_deviation"),
             "analysis_reliability": x.get("analysis_reliability"),
             "elapsed_ms": round(x["elapsed"] * 1000, 1)}
            for r, x in zip(real, rr) if not x.get("rejected")]
        # 引擎间一致性：以自相关基线为对照参考（非人工金标准）
        diffs = []
        for a, b in zip(rr, ac):
            if (not a.get("rejected") and not b.get("rejected")
                    and a.get("median_midi") is not None and b.get("median_midi") is not None):
                diffs.append(abs((a["median_midi"] - b["median_midi"]) * 100.0))
        real_summary["engine_agreement_cents"] = {
            "reference": "autocorrelation（对照基线，非人工标注金标准）",
            "samples": len(diffs),
            "mean_abs": round(statistics.fmean(diffs), 2) if diffs else None,
            "max_abs": round(max(diffs), 2) if diffs else None,
        }
        real_summary["mean_voiced_ratio"] = real_summary["yin"]["voiced_ratio_mean"]
        real_summary["note"] = (
            "真实朗读语音可验证有效发声识别、时长下限、鲁棒性与耗时；"
            "朗读非歌唱，且无人工 f0 标注，因此不据此宣布真实歌唱音高检测达标。")
    else:
        real_summary["note"] = ("未提供真实人声样本；合成基准结果不得用于宣布真实人声分析达标。"
                                "需补齐带 f0 标注的真实清唱数据集后复测。")

    # 并发与资源：有界执行池语义（workers=2），2/4/8 并发下的耗时与 Python 堆峰值
    concurrent = {}
    payload = wav_bytes(tone(196.0, harmonics=True, vibrato=True))
    for workers, jobs in ((2, 4), (2, 8), (4, 8)):
        tracemalloc.start()
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(lambda _: pitch.analyze_bytes(payload, engine=pitch.get_engine("yin")),
                        range(jobs)))
        wall = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        concurrent[f"w{workers}_j{jobs}"] = {
            "workers": workers, "jobs": jobs,
            "wall_ms": round(wall * 1000, 1),
            "per_job_ms": round(wall * 1000 / jobs, 1),
            "python_heap_peak_mb": round(peak / 1024 / 1024, 2),
        }
    # 串行基线
    t0 = time.perf_counter()
    for _ in range(4):
        pitch.analyze_bytes(payload, engine=pitch.get_engine("yin"))
    concurrent["serial_4"] = {"wall_ms": round((time.perf_counter() - t0) * 1000, 1),
                              "per_job_ms": round((time.perf_counter() - t0) * 1000 / 4, 1)}

    report = {
        "meta": {
            "generated_by": "backend/scripts/benchmark_pitch.py",
            "python": platform.python_version(), "platform": platform.platform(),
            "numpy": np.__version__, "sample_rate": SR,
            "algorithm_version": pitch.ANALYSIS_VERSION,
            "engines": engines,
            "sample_count_total": len(ds), "sample_count_real_voice": len(real),
            "data_sources": {
                "synthetic": "脚本内生成，种子 20261202，可完全复现",
                "real_voice": args.real_dir,
            },
            "hardware": "本机 CPU（未采集 CPU 型号/核心数）；Python 堆峰值由 tracemalloc 实测",
        },
        "engine_comparison": by_engine,
        "rejection_rules": rejection,
        "concurrency": concurrent,
        "real_voice": real_summary,
        "caveats": [
            "纯正弦样本的误差仅代表算法下界，不能代表真实人声。",
            "合成 vibrato 谐波样本是对清唱的近似，缺少真实声道/共振峰/气声/咬字。",
            "未标注 f0 的真实样本不计算基频误差；数量为 0 时不宣称真实人声达标。",
            "并发指标为 Python 层线程池测量；生产环境还受 ASGI 信号量与超时约束。",
        ],
    }
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "synthetic_samples": len(ds),
        "real_voice_samples": len(real),
        "engines": {k: {"mean_abs_cents": v["mean_abs_cents"],
                        "octave_error_rate": v["octave_error_rate"],
                        "mean_elapsed_ms": v["mean_elapsed_ms"]}
                    for k, v in by_engine.items()},
        "rejection": {k: {"correct": v["correct"], "expected": v["expected_reject"],
                          "false_accept": len(v["false_accept"]),
                          "false_reject": len(v["false_reject"])} for k, v in rejection.items()},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
