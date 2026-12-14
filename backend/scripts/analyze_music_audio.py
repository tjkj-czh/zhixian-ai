"""Reproducible technical measurements for rendered music files.

This script reports signal and loudness properties. It does not assign an
artistic quality score or replace human listening.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np


LOUDNESS_PATTERNS = {
    "integrated_lufs": re.compile(r"\bI:\s*(-?\d+(?:\.\d+)?)\s+LUFS"),
    "loudness_range_lu": re.compile(r"\bLRA:\s*(\d+(?:\.\d+)?)\s+LU"),
    "true_peak_dbtp": re.compile(r"\bPeak:\s*(-?\d+(?:\.\d+)?)\s+dBFS"),
}


def _run(command: list[str], *, binary: bool = False):
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode:
        error = result.stderr.decode("utf-8", "replace")[-2000:]
        raise RuntimeError(f"Command failed ({result.returncode}): {error}")
    return result.stdout if binary else result.stdout.decode("utf-8", "replace")


def _db(value: float) -> float | None:
    if value <= 0 or not np.isfinite(value):
        return None
    return round(float(20 * np.log10(value)), 3)


def _frequency_energy(samples: np.ndarray, sample_rate: int) -> dict[str, float | None]:
    names = ("20_60_hz", "60_250_hz", "250_2000_hz", "2000_8000_hz", "above_8000_hz")
    edges = ((20, 60), (60, 250), (250, 2000), (2000, 8000), (8000, sample_rate / 2 + 1))
    window_size = min(sample_rate, len(samples))
    if window_size < 256:
        return dict.fromkeys(names)
    window = np.hanning(window_size).astype(np.float64)[:, None]
    frequency = np.fft.rfftfreq(window_size, 1 / sample_rate)
    totals = np.zeros(len(edges), dtype=np.float64)
    hop = max(1, window_size // 2)
    frame_count = 0
    for start in range(0, len(samples) - window_size + 1, hop):
        spectrum = np.fft.rfft(samples[start:start + window_size].astype(np.float64) * window, axis=0)
        power = np.abs(spectrum) ** 2
        for index, (low, high) in enumerate(edges):
            mask = (frequency >= low) & (frequency < high)
            if np.any(mask):
                totals[index] += float(power[mask].sum())
        frame_count += 1
    total = float(totals.sum())
    if not frame_count or total <= 0:
        return dict.fromkeys(names)
    return {name: round(float(value / total * 100), 3) for name, value in zip(names, totals)}


def measure_samples(samples: np.ndarray, sample_rate: int) -> dict:
    """Measure decoded float samples shaped as frames by channels."""
    if samples.ndim != 2 or samples.shape[0] == 0 or samples.shape[1] == 0:
        raise ValueError("Audio samples must be a non-empty frames-by-channels array")
    if sample_rate <= 0 or not np.isfinite(samples).all():
        raise ValueError("Audio samples or sample rate are invalid")

    values = samples.astype(np.float64, copy=False)
    peak = float(np.max(np.abs(values)))
    rms = float(np.sqrt(np.mean(values ** 2)))
    frame_size = max(1, round(sample_rate * 0.4))
    block_levels = []
    silent_frames = 0
    total_frames = 0
    for start in range(0, len(values), frame_size):
        block = values[start:start + frame_size]
        level = float(np.sqrt(np.mean(block ** 2)))
        block_levels.append(_db(level))
        total_frames += 1
        silent_frames += level < 0.001

    channel_correlation = None
    if values.shape[1] == 2:
        stride = max(1, len(values) // 500_000)
        left, right = values[::stride, 0], values[::stride, 1]
        if np.std(left) > 0 and np.std(right) > 0:
            channel_correlation = round(float(np.corrcoef(left, right)[0, 1]), 5)

    finite_levels = np.asarray([level for level in block_levels if level is not None])
    dynamics = ({"block_rms_p10_dbfs": round(float(np.percentile(finite_levels, 10)), 3),
                 "block_rms_p50_dbfs": round(float(np.percentile(finite_levels, 50)), 3),
                 "block_rms_p90_dbfs": round(float(np.percentile(finite_levels, 90)), 3)}
                if finite_levels.size else {})
    return {
        "duration_seconds": round(len(values) / sample_rate, 4),
        "sample_rate_hz": sample_rate,
        "channels": int(values.shape[1]),
        "sample_peak_dbfs": _db(peak),
        "rms_dbfs": _db(rms),
        "crest_factor_db": round(_db(peak) - _db(rms), 3) if peak > 0 and rms > 0 else None,
        "samples_at_or_above_0_999": int(np.count_nonzero(np.abs(values) >= 0.999)),
        "samples_outside_full_scale": int(np.count_nonzero(np.abs(values) > 1.0)),
        "near_silence_ratio_400ms_below_minus_60_dbfs": round(silent_frames / max(1, total_frames), 5),
        "stereo_correlation": channel_correlation,
        "block_dynamics_dbfs": dynamics,
        "frequency_energy_percent": _frequency_energy(values, sample_rate),
    }


def _measure_loudness(path: Path, ffmpeg: str) -> dict:
    command = [ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
               "-filter_complex", "ebur128=peak=true", "-f", "null", "-"]
    completed = subprocess.run(command, capture_output=True, check=False)
    output = completed.stderr.decode("utf-8", "replace")
    if completed.returncode:
        raise RuntimeError(f"FFmpeg EBU R128 measurement failed: {output[-2000:]}")
    return _parse_loudness(output)


def _parse_loudness(output: str) -> dict:
    summary_start = output.rfind("Summary:")
    if summary_start >= 0:
        output = output[summary_start:]
    result = {}
    for key, pattern in LOUDNESS_PATTERNS.items():
        match = pattern.search(output)
        result[key] = float(match.group(1)) if match else None
    return result


def analyze_file(path: Path, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe") -> dict:
    path = path.expanduser().resolve(strict=True)
    probe = json.loads(_run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]))
    stream = next((item for item in probe.get("streams", []) if item.get("codec_type") == "audio"), None)
    if not stream or not stream.get("sample_rate") or not stream.get("channels"):
        raise ValueError("The file does not contain a measurable audio stream")
    sample_rate, channels = int(stream["sample_rate"]), int(stream["channels"])
    raw = _run([ffmpeg, "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "f32le",
                "-acodec", "pcm_f32le", "-"], binary=True)
    frame_width = channels * 4
    if len(raw) % frame_width:
        raise ValueError("Decoded sample bytes are not aligned to the audio channel count")
    samples = np.frombuffer(raw, dtype="<f4").reshape(-1, channels)
    metrics = measure_samples(samples, sample_rate)
    metrics["source"] = {
        "file_name": path.name,
        "format_name": (probe.get("format") or {}).get("format_name"),
        "codec_name": stream.get("codec_name"),
        "sample_format": stream.get("sample_fmt"),
        "bits_per_sample": stream.get("bits_per_sample") or stream.get("bits_per_raw_sample") or None,
        "bit_rate": stream.get("bit_rate") or (probe.get("format") or {}).get("bit_rate"),
        "file_size_bytes": path.stat().st_size,
    }
    metrics.update(_measure_loudness(path, ffmpeg))
    metrics["assessment_note"] = "Technical measurements only. Artistic quality requires controlled human listening."
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="Audio file to measure")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    args = parser.parse_args()
    try:
        result = analyze_file(args.audio, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(f"Audio measurement failed: {error}", file=sys.stderr)
        return 2
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
