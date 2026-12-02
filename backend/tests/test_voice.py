"""阶段三验收：声音上传、音域测试、画像隔离与曲风推荐。"""
import io
import math
import struct
import uuid
import wave

API = "/api/v1"


def _wav(seconds=4.0, base=440.0, sr=22050, amp=0.35) -> bytes:
    """生成带轻微滑音的正弦波 WAV，用于触发基频检测。"""
    n = int(sr * seconds)
    frames = bytearray()
    for i in range(n):
        f = base * (1.0 + 0.06 * math.sin(2 * math.pi * i / sr * 0.7))
        v = int(amp * 32767 * math.sin(2 * math.pi * f * i / sr))
        frames += struct.pack("<h", max(-32768, min(32767, v)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def _register(client, name=None, password="secret123"):
    name = name or ("v" + uuid.uuid4().hex[:10])
    resp = client.post(f"{API}/auth/register", json={"username": name, "password": password})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return name, data["token"], data["user"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _upload(client, token, data=None, filename="voice.wav", name="测试声色"):
    files = {"audio": (filename, data if data is not None else _wav(), "audio/wav")}
    return client.post(f"{API}/voice/upload", files=files, data={"name": name}, headers=_auth(token))


def test_upload_wav_creates_profile(client):
    _, token, _ = _register(client)
    resp = _upload(client, token)
    assert resp.status_code == 200, resp.text
    profile = resp.json()["profile"]
    assert profile["source"] == "upload"
    assert profile["voice_type"]
    assert 30 <= profile["min_midi"] <= profile["max_midi"] <= 100
    assert profile["consent_scope"] == {"analyze": True, "synthesize": False, "train": False}
    assert profile["features"]["sample_count"] >= 5
    assert 0.0 <= profile["confidence"] <= 1.0


def test_upload_rejects_non_wav(client):
    _, token, _ = _register(client)
    resp = _upload(client, token, data=b"RIFF....", filename="song.mp3")
    assert resp.status_code == 400
    assert "WAV" in resp.json()["detail"]


def test_upload_rejects_empty_file(client):
    _, token, _ = _register(client)
    resp = _upload(client, token, data=b"")
    assert resp.status_code == 400
    assert "空" in resp.json()["detail"]


def test_upload_rejects_corrupt_wav(client):
    _, token, _ = _register(client)
    resp = _upload(client, token, data=b"not-a-real-wav-file")
    assert resp.status_code == 400


def test_upload_rejects_too_short_audio(client):
    _, token, _ = _register(client)
    resp = _upload(client, token, data=_wav(seconds=0.1))
    assert resp.status_code == 400
    assert "太短" in resp.json()["detail"]


def test_upload_requires_login(client):
    files = {"audio": ("voice.wav", _wav(), "audio/wav")}
    assert client.post(f"{API}/voice/upload", files=files).status_code == 401


def test_profiles_isolated_between_users(client):
    _, token_a, _ = _register(client)
    _, token_b, _ = _register(client)
    assert _upload(client, token_a).status_code == 200

    list_a = client.get(f"{API}/voice/profiles", headers=_auth(token_a)).json()["profiles"]
    assert len(list_a) == 1
    list_b = client.get(f"{API}/voice/profiles", headers=_auth(token_b)).json()["profiles"]
    assert list_b == []

    other = list_a[0]["id"]
    assert client.get(f"{API}/voice/profiles/{other}", headers=_auth(token_b)).status_code == 404


def test_range_test_creates_profile(client):
    _, token, _ = _register(client)
    hits = [52, 55, 57, 60, 62, 64]
    resp = client.post(f"{API}/voice/range-test", json={"name": "我的音域", "hits": hits}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    profile = resp.json()["profile"]
    assert profile["source"] == "test"
    # 服务端用 5%/95% 百分位裁剪极端音高，故用区间断言
    assert profile["min_midi"] <= 53 and profile["max_midi"] >= 63
    assert profile["features"]["sample_count"] == len(hits)


def test_range_test_rejects_too_few_hits(client):
    _, token, _ = _register(client)
    resp = client.post(f"{API}/voice/range-test", json={"hits": [60]}, headers=_auth(token))
    assert resp.status_code == 400


def test_range_test_rejects_bad_payload(client):
    _, token, _ = _register(client)
    resp = client.post(f"{API}/voice/range-test", json={"hits": "not-a-list"}, headers=_auth(token))
    assert resp.status_code == 400


def test_range_test_requires_login(client):
    assert client.post(f"{API}/voice/range-test", json={"hits": [52, 55, 60]}).status_code == 401


def test_recommend_returns_real_payload(client):
    _, token, _ = _register(client)
    pid = client.post(f"{API}/voice/range-test", json={"hits": [52, 55, 57, 60, 64]}, headers=_auth(token)).json()["profile"]["id"]
    resp = client.get(f"{API}/voice/profiles/{pid}/recommend?topic=思乡", headers=_auth(token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["recommendations"]
    assert body["key_suggestion"]["key"]
    assert body["voice_summary"]["voice_type"]
    assert body["advice"]


def test_recommend_denied_for_other_user(client):
    _, token_a, _ = _register(client)
    _, token_b, _ = _register(client)
    pid = _upload(client, token_a).json()["profile"]["id"]
    assert client.get(f"{API}/voice/profiles/{pid}/recommend", headers=_auth(token_b)).status_code == 404


def test_delete_profile_removes_it(client):
    _, token, _ = _register(client)
    pid = _upload(client, token).json()["profile"]["id"]
    resp = client.delete(f"{API}/voice/profiles/{pid}", headers=_auth(token))
    assert resp.status_code == 200
    assert client.get(f"{API}/voice/profiles/{pid}", headers=_auth(token)).status_code == 404
    assert client.get(f"{API}/voice/profiles", headers=_auth(token)).json()["profiles"] == []


def test_delete_denied_for_other_user(client):
    _, token_a, _ = _register(client)
    _, token_b, _ = _register(client)
    pid = _upload(client, token_a).json()["profile"]["id"]
    assert client.delete(f"{API}/voice/profiles/{pid}", headers=_auth(token_b)).status_code == 404
    assert client.get(f"{API}/voice/profiles/{pid}", headers=_auth(token_a)).status_code == 200
