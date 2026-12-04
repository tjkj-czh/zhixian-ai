"""Measure the production voice upload endpoint on a local acceptance server."""
import argparse
import io
import json
import math
import secrets
import statistics
import time
import uuid
import wave
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import requests


def sample(index):
    seconds = 5
    rate = 22050
    t = np.arange(rate * seconds) / rate
    frequency = 196 * (1 + 0.01 * np.sin(2 * np.pi * 5 * t))
    phase = 2 * np.pi * np.cumsum(frequency) / rate
    envelope = np.minimum(1, t / 0.4) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.7 * t))
    signal = envelope * (0.35 * np.sin(phase) + 0.18 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase))
    # Vary the bytes without changing the pitch fixture or bypassing deduplication.
    pcm = (signal * 32767).astype("<i2")
    pcm[:4] = np.frombuffer(index.to_bytes(8, "little"), dtype="<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    return out.getvalue()


def benchmark(url, count, concurrency):
    api = url.rstrip("/") + "/api/v1"
    credentials = {"username": "load_" + uuid.uuid4().hex[:14], "password": "Load.56-" + secrets.token_urlsafe(18)}
    auth = requests.post(api + "/auth/register", json=credentials, timeout=10)
    auth.raise_for_status()
    headers = {"Authorization": "Bearer " + auth.json()["token"]}
    payloads = [sample(i) for i in range(count)]

    def upload(index):
        start = time.monotonic()
        try:
            response = requests.post(api + "/voice/upload", headers=headers, timeout=35,
                                     files={"audio": ("sample.wav", payloads[index], "audio/wav")})
            status = response.status_code
            error_code = None
            if status >= 400 and response.headers.get("Content-Type", "").startswith("application/json"):
                error_data = response.json().get("error")
                if isinstance(error_data, dict):
                    error_code = error_data.get("code")
        except requests.RequestException as error:
            status = type(error).__name__
            error_code = status
        return status, time.monotonic() - start, error_code

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        values = list(pool.map(upload, range(count)))
    elapsed = time.monotonic() - start
    statuses = Counter(status for status, _, _ in values)
    errors = Counter(code for _, _, code in values if code)
    durations = sorted(duration for _, duration, _ in values)
    probe_start = time.monotonic()
    try:
        ready = requests.get(url.rstrip("/") + "/api/ready", timeout=10).status_code
    except requests.RequestException as error:
        ready = type(error).__name__
    probe_seconds = time.monotonic() - probe_start
    payloads.append(sample(count))
    recovered, recovered_seconds, recovery_error = upload(count)
    return {
        "requests": count, "concurrency": concurrency,
        "status_counts": dict(statuses), "elapsed_seconds": elapsed,
        "error_counts": dict(errors),
        "median_seconds": statistics.median(durations),
        "p95_seconds": durations[math.ceil(len(durations) * 0.95) - 1],
        "ready_after_load": ready,
        "probe_seconds": probe_seconds,
        "upload_after_load": recovered,
        "recovery_upload_error": recovery_error,
        "recovery_upload_seconds": recovered_seconds,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("output", type=Path)
    parser.add_argument("--requests", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=16)
    args = parser.parse_args()
    if urlsplit(args.url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("This test uses a local acceptance server")
    if args.requests <= 0 or args.concurrency <= 0:
        parser.error("request count and concurrency must be positive")
    result = benchmark(args.url, args.requests, args.concurrency)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    if (not result["status_counts"].get(200) or result["ready_after_load"] != 200
            or result["upload_after_load"] != 200 or set(result["status_counts"]) - {200, 503}):
        raise SystemExit(1)

