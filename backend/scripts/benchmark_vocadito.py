"""Compare frame-level pitch estimates against the published vocadito annotations."""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path
from zipfile import ZipFile

import librosa
import numpy as np
import soundfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.pitch import YinEngine, _frame_metrics, analyze_bytes, AudioRejected

DATASET = "https://doi.org/10.5281/zenodo.5578807"
ARCHIVE_MD5 = "dea40fd18f14d899643c4ba221b33a46"
RATE = 22050
WINDOW = 2048
HOP = 512


def score(rows):
    references = np.concatenate([ref for ref, _ in rows])
    models = np.concatenate([est for _, est in rows])
    voiced = references > 0
    selected = models > 0
    both = voiced & selected
    error = 1200 * np.log2(models[both] / references[both])

    def rate(count, total):
        return float(count / total) if total else None

    return {
        "frames": int(len(references)),
        "reference_voiced_frames": int(voiced.sum()),
        "voicing_recall": rate(both.sum(), voiced.sum()),
        "voicing_false_alarm": rate((~voiced & selected).sum(), (~voiced).sum()),
        "raw_pitch_accuracy_at_50_cents": rate((np.abs(error) <= 50).sum(), voiced.sum()),
        "raw_chroma_accuracy_at_50_cents": rate((np.abs((error + 600) % 1200 - 600) <= 50).sum(), voiced.sum()),
        "mean_absolute_cents_on_jointly_voiced_frames": rate(np.abs(error).sum(), len(error)),
        "octave_error_rate_on_jointly_voiced_frames": rate((np.abs(np.abs(error) - 1200) <= 50).sum(), len(error)),
    }


def neural_models(rmvpe_weights):
    import torch
    import torchcrepe
    from infer.rmvpe import RMVPE

    # Load upstream state dictionaries with PyTorch's restricted unpickler.
    os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
    torch.set_num_threads(2)
    torch.manual_seed(0)
    rmvpe = RMVPE(str(rmvpe_weights), is_half=False, device="cpu")

    def crepe(audio):
        pitch, periodicity = torchcrepe.predict(
            torch.from_numpy(audio)[None], 16000, hop_length=160, fmin=65, fmax=1100,
            model="tiny", return_periodicity=True, batch_size=512, device="cpu",
        )
        return torch.where(periodicity >= 0.21, pitch, 0).numpy()[0]

    return {"crepe_tiny": crepe, "rmvpe": rmvpe.infer_from_audio}


def nearest_frames(times, target):
    right = np.clip(np.searchsorted(times, target), 1, len(times) - 1)
    return np.where(target - times[right - 1] <= times[right] - target, right - 1, right)


def vocadito_clips(archive):
    with ZipFile(archive) as samples:
        for name in sorted(n for n in samples.namelist() if n.startswith("Audio/") and n.endswith(".wav")):
            stem = Path(name).stem
            label = "Annotations/F0/" + stem + "_f0.csv"
            ref = np.loadtxt(io.BytesIO(samples.read(label)), delimiter=",")
            yield stem, samples.read(name), ref


def vocalset_clips(folder, manifest):
    for row in manifest:
        stem = row["name"]
        if stem != Path(stem).name:
            raise ValueError("Invalid clip name")
        raw = (folder / (stem + ".wav")).read_bytes()
        label = (folder / (stem + ".csv")).read_bytes()
        if (hashlib.sha256(raw).hexdigest() != row["audio_sha256"]
                or hashlib.sha256(label).hexdigest() != row["f0_sha256"]):
            raise ValueError(f"Clip or annotation checksum differs: {stem}")
        records = csv.reader(io.StringIO(label.decode("utf-8-sig")))
        next(records)
        reference = np.array([(float(row[0]), float(row[1])) for row in records if row and row[0].strip()])
        yield stem, raw, reference


def evaluate(clips, metadata, candidates=None):
    candidates = candidates or {}
    outputs = {model: [] for model in ("yin", "pyin", *candidates)}
    times = {model: [] for model in outputs}
    rejections = {}
    for name, raw, ref in clips:
        signal, sr = soundfile.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        x = librosa.resample(signal.mean(axis=1), orig_sr=sr, target_sr=RATE)
        count = 1 + (len(x) - WINDOW) // HOP
        t = (np.arange(count) * HOP + WINDOW / 2) / RATE
        reference = ref[nearest_frames(ref[:, 0], t), 1]
        rms = np.array([np.sqrt(np.mean(x[i:i + WINDOW] ** 2)) for i in range(0, len(x) - WINDOW + 1, HOP)] + [0.0])
        floor = max(0.006, min(np.percentile(rms, 10) * 1.8, np.percentile(rms, 50) * 0.30))

        start = time.perf_counter()
        frames = _frame_metrics(x, RATE, WINDOW, HOP, YinEngine(), 65.0, 1100.0, floor)
        yin = np.array([0.0 if f.midi is None else 440 * 2 ** ((f.midi - 69) / 12) for f in frames])
        times["yin"].append(time.perf_counter() - start)
        outputs["yin"].append((reference, yin))

        start = time.perf_counter()
        f0, _, _ = librosa.pyin(x, fmin=65, fmax=1100, sr=RATE, frame_length=WINDOW, hop_length=HOP, center=False)
        times["pyin"].append(time.perf_counter() - start)
        outputs["pyin"].append((reference, np.nan_to_num(f0)))

        if candidates:
            audio = librosa.resample(signal.mean(axis=1), orig_sr=sr, target_sr=16000)
            for model, predict in candidates.items():
                start = time.perf_counter()
                prediction = predict(audio)
                times[model].append(time.perf_counter() - start)
                native_times = np.arange(len(prediction)) * 0.01
                outputs[model].append((reference, prediction[nearest_frames(native_times, t)]))

        try:
            analyze_bytes(raw)
        except AudioRejected as error:
            rejections[name] = error.code
        if len(outputs["yin"]) % 20 == 0:
            print(f"Evaluated {len(outputs['yin'])} clips", flush=True)

    return {
        **metadata,
        "clips": len(outputs["yin"]), "sample_rate_hz": RATE, "window": WINDOW, "hop": HOP,
        "pyin_version": librosa.__version__, "upload_rejections": rejections,
        "models": {model: {**score(rows), "clip_seconds_median": float(np.median(times[model])),
                           "clip_seconds_p95": float(np.percentile(times[model], 95))}
                   for model, rows in outputs.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rmvpe-weights", type=Path,
                        help="also compare CREPE tiny and RMVPE using optional upstream packages")
    parser.add_argument("--vocalset", action="store_true", help="input is a folder with paired audio and labels")
    args = parser.parse_args()
    if args.vocalset:
        manifest = json.loads((args.input / "manifest.json").read_text(encoding="utf-8"))
        clips = vocalset_clips(args.input, manifest)
        metadata = {
            "dataset": "https://doi.org/10.5281/zenodo.1442513",
            "annotations": "https://doi.org/10.5281/zenodo.7061507",
            "reference_method": "pYIN, Smart-Median smoothing, and author review. Reference is not independent of pYIN.",
            "license": "CC-BY-4.0",
            "singers": len({row["singer"] for row in manifest}),
        }
    else:
        with args.input.open("rb") as stream:
            if hashlib.file_digest(stream, "md5").hexdigest() != ARCHIVE_MD5:
                raise SystemExit("Archive checksum differs from the published record")
        clips = vocadito_clips(args.input)
        metadata = {"dataset": DATASET, "license": "CC-BY-4.0", "archive_md5": ARCHIVE_MD5}
    candidates = neural_models(args.rmvpe_weights) if args.rmvpe_weights else None
    args.output.write_text(json.dumps(evaluate(clips, metadata, candidates), indent=2) + "\n", encoding="utf-8")

