"""阶段三契约与边界测试：真实测量、null 语义、限额、去重、清理任务、参数交接。"""
import io
import math
import struct
import uuid
import wave

import pytest

from app.core.database import SessionLocal
from app.domain.models import StorageCleanupTask, User

API = "/api/v1"


# --------------------------------------------------------------------------- 音频工具


def _wav(seconds=4.0, base=196.0, sr=22050, amp=0.32, vibrato=5.0) -> bytes:
    n = int(sr * seconds)
    frames = bytearray()
    phase = 0.0
    for i in range(n):
        f = base * (1.0 + 0.01 * math.sin(2 * math.pi * vibrato * i / sr))
        phase += 2 * math.pi * f / sr
        v = (amp * math.sin(phase) + 0.18 * amp * math.sin(2 * phase)
             + 0.08 * amp * math.sin(3 * phase))
        frames += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def _noise(seconds=4.0, sr=22050) -> bytes:
    import random
    rnd = random.Random(7)
    frames = bytearray()
    for _ in range(int(sr * seconds)):
        frames += struct.pack("<h", int(rnd.gauss(0, 0.05) * 32767))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def _chord(seconds=4.0, sr=22050) -> bytes:
    n = int(sr * seconds)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        v = sum(0.16 * math.sin(2 * math.pi * f * t) for f in (261.6, 329.6, 392.0))
        frames += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def _register(client):
    name = "c" + uuid.uuid4().hex[:10]
    resp = client.post(f"{API}/auth/register", json={"username": name, "password": "secret123"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return name, data["token"], data["user"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _upload(client, token, data, filename="voice.wav"):
    files = {"audio": (filename, data, "audio/wav")}
    return client.post(f"{API}/voice/upload", files=files, data={"name": "测试声色"},
                       headers=_auth(token))


# --------------------------------------------------------------------------- 契约


def test_upload_profile_reports_measurement_metadata(client):
    _, token, _ = _register(client)
    resp = _upload(client, token, _wav())
    assert resp.status_code == 200, resp.text
    p = resp.json()["profile"]
    f = p["features"]
    assert p["measurement_source"] == "uploaded_audio"
    assert p["algorithm_version"] == "numpy-yin-1.1.0"
    assert p["data_quality"]["grade"] in {"good", "fair", "poor"}
    assert p["measured_at"] and p["assessed_at"]
    assert f["comfortable_range"]["method"]
    assert f["timbre"]["spectral_centroid_hz"] > 0
    assert f["pitch_deviation"]["mean_cents"] >= 0
    # 自由演唱没有目标音高，不得生成音准评分
    assert f["pitch_accuracy"] is None
    assert f["target_stability"] is None
    # 不得输出声部/性别结论
    assert "男" not in (p["voice_type"] or "")
    assert "女" not in (p["voice_type"] or "")


def test_manual_range_has_no_acoustic_measurements(client):
    _, token, _ = _register(client)
    resp = client.post(f"{API}/voice/range-test",
                       json={"name": "自评", "hits": [52, 55, 57, 60, 64]},
                       headers=_auth(token))
    assert resp.status_code == 200, resp.text
    p = resp.json()["profile"]
    f = p["features"]
    assert p["source"] == "test"
    assert p["measurement_source"] == "manual_assessment"
    assert p["algorithm_version"] is None
    assert p["measured_at"] is None
    for key in ("brightness", "pitch_deviation", "analysis_reliability",
                "target_stability", "pitch_accuracy", "voiced_ratio"):
        assert f[key] is None, key
    assert p["confidence"] is None
    assert f["audio_quality"]["kind"] == "self_reported"


def test_live_range_requires_confidence_and_duration(client):
    _, token, _ = _register(client)
    # 只给音高，没有测量字段
    bad = client.post(f"{API}/voice/range-test",
                      json={"mode": "live_pitch_test", "hits": [60, 62]},
                      headers=_auth(token))
    assert bad.status_code == 400

    # 置信度低于阈值，全部被拒
    weak = client.post(f"{API}/voice/range-test", json={
        "mode": "live_pitch_test",
        "hits": [{"midi": 60, "confidence": 0.2, "duration": 0.5, "deviation_cents": 10},
                 {"midi": 62, "confidence": 0.3, "duration": 0.5, "deviation_cents": 12}],
    }, headers=_auth(token))
    assert weak.status_code == 400
    assert "有效发声不足" in weak.json()["detail"]


def test_live_range_computes_measured_stability(client):
    _, token, _ = _register(client)
    hits = [
        {"midi": 57, "confidence": 0.9, "duration": 0.8, "deviation_cents": 15},
        {"midi": 59, "confidence": 0.85, "duration": 0.7, "deviation_cents": 80},
        {"midi": 60, "confidence": 0.92, "duration": 0.9, "deviation_cents": 20},
        {"midi": 62, "confidence": 0.88, "duration": 0.6, "deviation_cents": 25},
        {"midi": 64, "confidence": 0.8, "duration": 0.5, "deviation_cents": 30},
    ]
    resp = client.post(f"{API}/voice/range-test", json={
        "mode": "live_pitch_test", "hits": hits, "engine_version": "client-yin-1.0.0",
    }, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    p = resp.json()["profile"]
    f = p["features"]
    assert p["measurement_source"] == "live_pitch_test"
    assert p["algorithm_version"] == "client-yin-1.0.0"
    # 4/5 个音在容差内
    assert f["target_stability"] == pytest.approx(0.8)
    assert f["audio_quality"]["accepted_notes"] == 5
    assert f["thresholds"]["min_confidence"] > 0


def test_range_payload_limits(client):
    _, token, _ = _register(client)
    too_many = client.post(f"{API}/voice/range-test",
                           json={"hits": list(range(30, 60))}, headers=_auth(token))
    assert too_many.status_code == 400

    infinite = client.post(f"{API}/voice/range-test",
                           content='{"hits": [1e400, 60]}',
                           headers={**_auth(token), "Content-Type": "application/json"})
    assert infinite.status_code == 400


# --------------------------------------------------------------------------- 音频准入


def test_upload_rejects_silence_noise_and_polyphonic(client):
    _, token, _ = _register(client)
    silent = b"\x00\x00" * 22050 * 4
    assert _upload(client, token, silent).status_code == 400
    assert _upload(client, token, _noise()).status_code == 400
    music = _upload(client, token, _chord())
    assert music.status_code == 400
    assert "复调" in music.json()["detail"] or "器乐" in music.json()["detail"]


def test_upload_accepts_weak_fundamental_with_consistent_harmonics(client):
    import numpy as np
    from scripts.benchmark_pitch import wav_bytes

    sr = 22050
    t = np.arange(4 * sr) / sr
    phase = 2 * np.pi * 185 * t
    signal = 0.005 * np.sin(phase) + 0.30 * np.sin(2 * phase) + 0.24 * np.sin(3 * phase)
    _, token, _ = _register(client)
    response = _upload(client, token, wav_bytes(signal))
    assert response.status_code == 200, response.text
    profile = response.json()["profile"]
    assert profile["algorithm_version"] == "numpy-yin-1.1.0"
    assert profile["features"]["analysis_version"] == "zx-pitch-2.0.2"
    assert profile["features"]["median_midi"] == pytest.approx(54.0, abs=0.2)
    assert profile["max_midi"] - profile["min_midi"] < 0.2
    assert profile["comfort_max_midi"] - profile["comfort_min_midi"] < 0.2


def test_upload_rejects_oversize_before_full_read(client, monkeypatch):
    from app.api.v1 import voice as voice_api
    monkeypatch.setattr(voice_api, "MAX_BYTES", 200_000)
    monkeypatch.setattr(voice_api, "AUDIO_LIMITS", voice_api.pitch.AudioLimits(max_bytes=200_000))
    _, token, _ = _register(client)
    resp = _upload(client, token, _wav(seconds=5.0))
    assert resp.status_code == 413


def test_duplicate_upload_rejected(client):
    _, token, _ = _register(client)
    data = _wav()
    assert _upload(client, token, data).status_code == 200
    dup = _upload(client, token, data)
    assert dup.status_code == 409
    assert "重复" in dup.json()["detail"]


# --------------------------------------------------------------------------- 限额 / 清理


def test_profile_limit_applies_to_both_paths(client, monkeypatch):
    from app.api.v1 import voice as voice_api
    monkeypatch.setattr(voice_api, "MAX_PROFILES", 2)
    _, token, _ = _register(client)
    assert _upload(client, token, _wav()).status_code == 200
    ok = client.post(f"{API}/voice/range-test", json={"hits": [55, 60]}, headers=_auth(token))
    assert ok.status_code == 200
    blocked_upload = _upload(client, token, _wav(base=220.0))
    assert blocked_upload.status_code == 400
    blocked_range = client.post(f"{API}/voice/range-test", json={"hits": [55, 60]},
                                headers=_auth(token))
    assert blocked_range.status_code == 400
    assert "上限" in blocked_range.json()["detail"]


def test_delete_failure_creates_cleanup_task_and_retry(client, monkeypatch):
    from app.api.v1 import voice as voice_api
    flag = {"fail": True}
    real_delete = voice_api.storage.delete

    def flaky(key):
        if flag["fail"]:
            raise OSError("simulated storage outage")
        return real_delete(key)

    monkeypatch.setattr(voice_api.storage, "delete", flaky)

    _, token, user = _register(client)
    pid = _upload(client, token, _wav()).json()["profile"]["id"]
    resp = client.delete(f"{API}/voice/profiles/{pid}", headers=_auth(token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["files"]["pending_cleanup"] == 1

    db = SessionLocal()
    try:
        tasks = db.query(StorageCleanupTask).filter_by(user_id=user["id"]).all()
        assert len(tasks) == 1 and tasks[0].status == "pending"
    finally:
        db.close()

    # 提升为管理员后重试清理
    db = SessionLocal()
    try:
        u = db.get(User, user["id"])
        u.role = "admin"
        db.commit()
    finally:
        db.close()

    flag["fail"] = False
    retry = client.post(f"{API}/voice/maintenance/cleanup/retry", headers=_auth(token))
    assert retry.status_code == 200, retry.text
    assert retry.json()["done"] >= 1

    listed = client.get(f"{API}/voice/maintenance/cleanup?status=done", headers=_auth(token))
    assert listed.status_code == 200
    assert any(t["status"] == "done" for t in listed.json()["tasks"])


# --------------------------------------------------------------------------- 推荐 / 交接


def _range_profile(client, token):
    return client.post(f"{API}/voice/range-test",
                       json={"hits": [52, 55, 57, 60, 62, 64]},
                       headers=_auth(token)).json()["profile"]


def test_recommend_is_explainable_and_not_probability(client):
    _, token, _ = _register(client)
    pid = _range_profile(client, token)["id"]
    body = client.get(f"{API}/voice/profiles/{pid}/recommend?topic=思乡",
                      headers=_auth(token)).json()
    assert body["statistical_accuracy"] is None
    assert "不是歌曲匹配概率" in body["rule_fit_disclaimer"]
    top = body["recommendations"][0]
    assert top["score_kind"] == "rule_fit"
    assert top["basis"] and all(isinstance(x, str) for x in top["basis"])
    # 人工自评不得产生明亮度等实测值
    assert body["voice_summary"]["brightness"] is None
    assert body["voice_summary"]["source_label"].startswith("人工自评")
    h = body["handoff"]
    for key in ("voice_profile_id", "profile_version", "topic", "recommended_style",
                "bpm", "key", "mode", "min_midi", "max_midi", "comfortable_range"):
        assert key in h
    assert h["comfortable_range"]["min_note"] is None


def test_compose_accepts_handoff_and_rejects_stale_version(client, monkeypatch):
    from app.services import lyrics_service
    monkeypatch.setattr(lyrics_service, "generate_vocal", lambda *_args, **_kwargs: (
        {"title": "村口的老树", "sections": [{"type": "主歌", "lines": ["月光落在老树旁", "归来时炊烟正长"]}]}, "llm"))
    _, token, _ = _register(client)
    profile = _range_profile(client, token)
    reco = client.get(f"{API}/voice/profiles/{profile['id']}/recommend?topic=思乡",
                      headers=_auth(token)).json()
    h = reco["handoff"]
    payload = {
        "topic": h["topic"], "clues": "村口的老树",
        "style": h["recommended_style"], "bpm": h["bpm"], "key": h["key"],
        "mode": h["mode"], "voice_profile_id": h["voice_profile_id"],
        "profile_version": h["profile_version"], "min_midi": h["min_midi"],
        "max_midi": h["max_midi"], "comfortable_range": h["comfortable_range"],
    }
    resp = client.post(f"{API}/projects/compose", json=payload, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["handoff"]["voice_profile_id"] == profile["id"]
    assert out["handoff"]["style"] == h["recommended_style"]

    stale = dict(payload, profile_version="0.1")
    assert client.post(f"{API}/projects/compose", json=stale,
                       headers=_auth(token)).status_code == 409

    wrong_range = dict(payload, min_midi=40.0, max_midi=90.0)
    assert client.post(f"{API}/projects/compose", json=wrong_range,
                       headers=_auth(token)).status_code == 409
