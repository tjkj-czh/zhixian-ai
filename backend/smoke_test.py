"""端到端冒烟测试：用 Flask test_client 走完整业务流程，无外部依赖。"""
import sys
import os
import json
import tempfile
import wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import create_app
from app.config import Config

# 用临时目录隔离测试数据
tmp = tempfile.mkdtemp(prefix="music_studio_smoke_")
Config.SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(tmp, "test.db")
Config.UPLOAD_FOLDER = os.path.join(tmp, "uploads")
Config.AUDIO_FOLDER = os.path.join(tmp, "audio")
Config.init_dirs()

app = create_app()
client = app.test_client()
results = []


def check(name, resp, expect=200):
    ok = resp.status_code == expect
    results.append((name, ok, resp.status_code))
    if not ok:
        print(f"[FAIL] {name}: {resp.status_code} {resp.get_data(as_text=True)[:300]}")
    else:
        print(f"[OK]   {name}: {resp.status_code}")
    return resp.get_json() if resp.is_json else None


# 1. 健康检查
check("health", client.get("/api/health"))

# 2. 注册 + 登录
r = check("register", client.post("/api/auth/register", json={
    "username": "smoke_user", "password": "test123456", "email": "smoke@test.com"}), 201)
check("register duplicate", client.post("/api/auth/register", json={
    "username": "smoke_user", "password": "test123456"}), 409)
check("login", client.post("/api/auth/login", json={
    "username": "smoke_user", "password": "wrongpwd"}), 401)
r = check("login ok", client.post("/api/auth/login", json={
    "username": "smoke_user", "password": "test123456"}))
token = r["token"]
H = {"Authorization": f"Bearer {token}"}
check("me", client.get("/api/auth/me", headers=H))

# 3. 音域测试
r = check("range test", client.post("/api/voice/range-test", headers=H, json={
    "name": "测试音域", "hits": [55, 57, 59, 60, 62, 64, 65, 67, 69, 71, 72], "brightness": 0.5}), 201)
pid = r["profile"]["id"]
print("       voice_type:", r["profile"]["voice_type"], "range:", r["profile"]["min_midi"], "-", r["profile"]["max_midi"])

# 4. 上传 WAV 分析（生成一段 220Hz 正弦波模拟人声）
wav_path = os.path.join(tmp, "test_voice.wav")
with wave.open(wav_path, "wb") as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(22050)
    t = np.linspace(0, 2, 22050 * 2, endpoint=False)
    # 模拟带轻微颤音的声音
    sig = 0.5 * np.sin(2 * np.pi * 220 * t + 0.3 * np.sin(2 * np.pi * 5 * t))
    wf.writeframes((sig * 20000).astype("<i2").tobytes())
with open(wav_path, "rb") as f:
    r = check("upload voice", client.post("/api/voice/upload", headers=H,
              data={"audio": (f, "voice.wav"), "name": "正弦声色"}), 201)
if r:
    print("       analyzed voice_type:", r["profile"]["voice_type"])
    pid2 = r["profile"]["id"]
else:
    pid2 = pid

check("list profiles", client.get("/api/voice/profiles", headers=H))

# 5. 曲风推荐
r = check("recommend", client.get(f"/api/voice/profiles/{pid}/recommend?topic=战争", headers=H))
print("       top style:", r["recommendations"][0]["style"] if r else "N/A")

# 6. 创作（走模板引擎，无需 API Key）
r = check("compose", client.post("/api/creation/compose", headers=H, json={
    "topic": "思乡",
    "clues": "一位离乡十年的旅人，在中秋夜看到月亮想起母亲做的饭菜",
    "style": "民谣",
    "bpm": 82,
    "voice_profile_id": pid,
}), 201)
song_id = r["song"]["id"] if r else None
print("       engine:", r["song"].get("engine") if r else "N/A",
      "audio:", r["song"]["audio_url"] if r else "N/A")
if r and r["song"].get("synth"):
    print("       synth duration:", r["song"]["synth"]["duration_seconds"], "s")

# 7. 作品库
check("list works", client.get("/api/works", headers=H))
r = check("get work", client.get(f"/api/works/{song_id}", headers=H))
check("list versions", client.get(f"/api/works/{song_id}/versions", headers=H))

# 8. 修改迭代 → 新版本
r = check("revise", client.post(f"/api/creation/songs/{song_id}/revise", headers=H, json={
    "instruction": "副歌情绪再强烈一些，把月亮改成炊烟，结尾加入归雁的意象"}), 201)
version_id = r["song"].get("current_version_id") if r else None
print("       new version:", r["song"].get("current_version_id") if r else "N/A",
      "engine:", r["song"].get("engine") if r else "N/A")

# 9. 版本切换
if version_id:
    check("activate version", client.post(f"/api/works/{song_id}/versions/{version_id}/activate", headers=H))

# 10. 音频文件可访问
if r and r["song"].get("audio_url"):
    check("serve audio", client.get(r["song"]["audio_url"]))

# 11. 权限隔离（不带 token）
check("auth required", client.get("/api/works"), 401)

# 汇总
passed = sum(1 for _, ok, _ in results if ok)
print(f"\n{'='*50}\nRESULT: {passed}/{len(results)} passed")
if passed != len(results):
    print("FAILED:", [n for n, ok, _ in results if not ok])
    sys.exit(1)
print("ALL SMOKE TESTS PASSED")
