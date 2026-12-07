"""Compare Spleeter stems and Basic Pitch note overlap on labeled WAV files."""

import argparse
import hashlib
import json
import os
import resource
import tempfile
import time
from importlib.metadata import version
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

STEM_RATE = 44100
STEM_BLOCK_SECONDS = 10
NOTE_HOP_SECONDS = 512 / 22050
STEM_FIELDS = ("backing_energy_share", "backing_share_p75", "vocal_active_share")
NOTE_FIELDS = ("note_coverage", "non_octave_overlap")


def stem_evidence(audio, sample_rate, separator):
    divisor = gcd(sample_rate, STEM_RATE)
    stereo = np.broadcast_to(audio, (len(audio), 2)).copy()
    stereo = resample_poly(stereo, STEM_RATE // divisor, sample_rate // divisor, axis=0)
    # Measure stem energy in 50 ms windows. Each chunk starts on that grid.
    window = STEM_RATE // 20
    chunk = STEM_RATE * STEM_BLOCK_SECONDS
    observations = []
    for start in range(0, len(stereo), chunk):
        part = stereo[start:start + chunk]
        usable = len(part) // window * window
        if not usable:
            continue
        stems = separator(part)
        observations.append(np.stack([
            np.mean(signal[:usable].reshape(-1, window, 2) ** 2, axis=(1, 2))
            for signal in (part, stems["vocals"], stems["accompaniment"])
        ], axis=1))
    mixture, vocals, backing = np.concatenate(observations).T
    active = mixture > max(1e-8, float(mixture.max()) * 0.001)
    if not np.any(active):
        return dict.fromkeys(STEM_FIELDS, 0.0)
    vocal_power, backing_power = vocals[active], backing[active]
    share = backing_power / np.maximum(vocal_power + backing_power, 1e-12)
    return {
        "backing_energy_share": float(backing_power.sum() / max((vocal_power + backing_power).sum(), 1e-12)),
        "backing_share_p75": float(np.percentile(share, 75)),
        "vocal_active_share": float(np.mean(vocal_power > 0.1 * mixture[active])),
    }


def note_evidence(events, duration):
    frames = np.arange(NOTE_HOP_SECONDS / 2, duration, NOTE_HOP_SECONDS)
    pitch_classes = np.zeros((12, len(frames)), dtype=bool)
    for start, end, midi, *_ in events:
        left, right = np.searchsorted(frames, (start, end))
        pitch_classes[midi % 12, left:right] = True
    sounding = pitch_classes.sum(axis=0)
    active = int(np.count_nonzero(sounding))
    return {
        "note_coverage": active / max(1, len(frames)),
        "non_octave_overlap": int(np.count_nonzero(sounding > 1)) / max(1, active),
    }


def evaluate(rows):
    development = [row for row in rows if row["split"] == "development"]
    outcome = [row for row in rows if row["split"] != "development"]

    def predict(fields, labels=None):
        training = [row for row in development if labels is None or row["label"] in labels]
        classifier = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced"))
        classifier.fit([[row["evidence"][name] for name in fields] for row in training],
                       [row["label"] == "solo" for row in training])
        return classifier.predict([[row["evidence"][name] for name in fields] for row in outcome])

    # The vocal-presence classifier can accept accompanied singing. The note classifier
    # checks whether a recording with vocals contains evidence of more than one part.
    vocal = predict(STEM_FIELDS, {"solo", "guitar", "instrument", "speech"})
    solo = predict(NOTE_FIELDS, {"solo", "accompanied", "polyphony"})
    decisions = {
        "stems": predict(STEM_FIELDS),
        "notes": predict(NOTE_FIELDS),
        "combined": predict(STEM_FIELDS + NOTE_FIELDS),
        "vocal_presence": vocal,
        "single_part": solo,
        "staged": vocal & solo,
    }
    result = {}
    for model, accepted in decisions.items():
        counts = {}
        for row, decision in zip(outcome, accepted, strict=True):
            group = counts.setdefault(row["split"], {}).setdefault(row["label"], {"samples": 0, "accepted": 0})
            group["samples"] += 1
            group["accepted"] += int(decision)
        result[model] = counts
    return result


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_separator():
    import tensorflow as tf
    from spleeter.separator import create_estimator
    from spleeter.utils.configuration import load_configuration

    estimator = create_estimator(load_configuration("spleeter:2stems"), MWF=False)

    def serving_input():
        features = {
            "waveform": tf.compat.v1.placeholder(tf.float32, [None, 2], name="waveform"),
            "audio_id": tf.compat.v1.placeholder(tf.string, [], name="audio_id"),
        }
        return tf.estimator.export.ServingInputReceiver(features, features.copy())

    # Export the official inference graph once so each clip uses the same loaded weights.
    with tempfile.TemporaryDirectory() as directory:
        path = os.fsdecode(estimator.export_saved_model(directory, serving_input))
        predictor = tf.saved_model.load(path).signatures["serving_default"]

    def separate(waveform):
        stems = predictor(waveform=tf.convert_to_tensor(waveform), audio_id=tf.constant(""))
        return {name: stems[name].numpy() for name in ("vocals", "accompaniment")}

    return separate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON rows with file, sha256, label and split")
    parser.add_argument("output", type=Path)
    parser.add_argument("--spleeter-model-dir", type=Path, required=True, help="Directory containing the 2stems checkpoint")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    labels = {"solo", "guitar", "instrument", "accompanied", "polyphony", "speech"}
    inputs = []
    development_hashes = {row["sha256"] for row in manifest if row["split"] == "development"}
    for row in manifest:
        path = (args.manifest.parent / row["file"]).resolve()
        if row["label"] not in labels or sha256(path) != row["sha256"]:
            raise ValueError(f"Unexpected label or checksum for {row['file']}")
        if row["split"] != "development" and row["sha256"] in development_hashes:
            raise ValueError(f"Evaluation input also occurs in development: {row['file']}")
        inputs.append((row, path))

    checkpoint = args.spleeter_model_dir.resolve() / "2stems"
    checkpoint_files = sorted(checkpoint.glob("model.*"))
    if not (checkpoint / "checkpoint").is_file() or not checkpoint_files:
        raise SystemExit("Supply the local Spleeter two-stem checkpoint.")
    os.environ["MODEL_PATH"] = str(checkpoint.parent)

    import onnxruntime as ort
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model, run_inference
    from basic_pitch.note_creation import model_output_to_notes

    class CpuNoteModel(Model):
        def __init__(self, path):
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            self.model_type = self.MODEL_TYPES.ONNX
            self.model = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])

    started = time.perf_counter()
    separator = load_separator()
    note_model_path = build_icassp_2022_model_path(FilenameSuffix.onnx)
    note_model = CpuNoteModel(note_model_path)
    rows = []
    for metadata, path in inputs:
        audio, rate = sf.read(path, dtype="float32", always_2d=True)
        duration = len(audio) / rate
        if not 3 <= duration <= 60:
            raise ValueError(f"Expected a 3–60 second WAV: {metadata['file']}")
        start = time.perf_counter()
        stems = stem_evidence(audio.mean(axis=1, keepdims=True), rate, separator)
        stems_seconds = time.perf_counter() - start
        start = time.perf_counter()
        activations = run_inference(path, note_model)
        _, notes = model_output_to_notes(activations, onset_thresh=0.5, frame_thresh=0.3,
                                        min_note_len=11, min_freq=65, max_freq=1100)
        rows.append({
            **metadata,
            "duration_seconds": duration,
            "stem_seconds": stems_seconds,
            "note_seconds": time.perf_counter() - start,
            "evidence": {**stems, **note_evidence(notes, duration)},
        })
        if len(rows) % 10 == 0:
            print(f"{len(rows)}/{len(inputs)}", flush=True)

    report = {
        "versions": {package: version(package) for package in ("spleeter", "basic-pitch", "tensorflow", "onnxruntime")},
        "models": {
            "spleeter_2stems_sha256": {path.name: sha256(path) for path in checkpoint_files},
            "basic_pitch_onnx_sha256": sha256(note_model_path),
        },
        "comparison": evaluate(rows),
        "elapsed_seconds": time.perf_counter() - started,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["comparison"], indent=2))


if __name__ == "__main__":
    main()
