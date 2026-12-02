# -*- coding: utf-8 -*-
"""V2.0 后端验证：导入检查 + API 冒烟（用 SQLite 临时库，避免依赖 PG 密码）。"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 强制覆盖为 SQLite 临时库
tmp = tempfile.mkdtemp(prefix="zhixian_v2_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(tmp, 'test.db')}"
os.environ["STORAGE_ROOT"] = os.path.join(tmp, "storage")

from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.core.database import Base, engine

results = []


def check(name, resp, expect=200):
    ok = resp.status_code == expect
    results.append((name, ok, resp.status_code))
    print(f"[{'OK' if ok else 'FAIL'}] {name}: {resp.status_code}")
    if not ok:
        print("   ", resp.text[:300])
    return resp.json() if resp.headers.get("content-type", "").startswith("application/json") else None


with TestClient(app) as c:
    check("health", c.get("/api/health"))
    check("root", c.get("/"))

    # 认证
    r = check("register", c.post("/api/v1/auth/register", json={
        "username": "zhixian_demo", "password": "123456", "display_name": "知弦用户"}), 200)
    check("register dup", c.post("/api/v1/auth/register", json={
        "username": "zhixian_demo", "password": "123456"}), 409)
    check("login bad", c.post("/api/v1/auth/login", json={
        "username": "zhixian_demo", "password": "wrong"}), 401)
    r = check("login", c.post("/api/v1/auth/login", json={
        "username": "zhixian_demo", "password": "123456"}))
    token = r["token"]
    H = {"Authorization": f"Bearer {token}"}
    check("me", c.get("/api/v1/auth/me", headers=H))

    # 管理员（把 demo 提权）
    from app.core.database import SessionLocal
    from app.domain.models import User
    db = SessionLocal()
    u = db.query(User).filter_by(username="zhixian_demo").first()
    u.role = "admin"
    db.commit()
    db.close()

    # 声音
    r = check("range test", c.post("/api/v1/voice/range-test", headers=H, json={
        "name": "音域测试", "hits": [55, 57, 59, 60, 62, 64, 65, 67, 69, 71, 72]}), 200)
    pid = r["profile"]["id"]
    check("list profiles", c.get("/api/v1/voice/profiles", headers=H))
    r = check("recommend", c.get(f"/api/v1/voice/profiles/{pid}/recommend?topic=思乡", headers=H))
    print("   top:", r["recommendations"][0]["style"] if r else "N/A")

    # 子期对话
    r = check("assistant session", c.post("/api/v1/assistant/sessions", headers=H, json={"title": "测试"}))
    sid = r["session"]["id"]
    r = check("assistant chat", c.post(f"/api/v1/assistant/sessions/{sid}/chat", headers=H,
                                       json={"message": "我想写一首关于思乡的歌"}))
    print("   engine:", r.get("engine") if r else "N/A")

    # 创作
    r = check("compose", c.post("/api/v1/projects/compose", headers=H, json={
        "topic": "思乡", "clues": "中秋夜，旅人想起母亲做的饭菜",
        "style": "民谣", "bpm": 82, "voice_profile_id": pid}), 200)
    project_id = r["id"] if r else None
    print("   engine:", r.get("engine") if r else "N/A", "audio:", r.get("audio_url") if r else "N/A")
    check("list projects", c.get("/api/v1/projects", headers=H))
    check("get project", c.get(f"/api/v1/projects/{project_id}", headers=H))
    check("project audio", c.get(f"/api/v1/projects/{project_id}/audio", headers=H))

    # 修改
    r = check("revise", c.post(f"/api/v1/projects/{project_id}/revise", headers=H,
                               json={"instruction": "副歌更强，加入归雁意象"}))
    print("   version:", r.get("version_no") if r else "N/A")
    if r:
        check("activate v1", c.post(f"/api/v1/projects/{project_id}/versions/{r['head_version_id']}/activate", headers=H))

    # 管理端
    check("admin overview", c.get("/api/v1/admin/overview", headers=H))
    check("admin models", c.get("/api/v1/admin/models", headers=H))
    check("admin tasks", c.get("/api/v1/admin/tasks", headers=H))
    check("admin users", c.get("/api/v1/admin/users", headers=H))
    check("admin quotas", c.get("/api/v1/admin/quotas", headers=H))
    check("admin audit", c.get("/api/v1/admin/audit", headers=H))
    check("admin costs", c.get("/api/v1/admin/costs", headers=H))

    check("auth required", c.get("/api/v1/projects"), 401)

passed = sum(1 for _, ok, _ in results if ok)
print(f"\n{'='*50}\nRESULT: {passed}/{len(results)} passed")
if passed != len(results):
    print("FAILED:", [n for n, ok, _ in results if not ok])
    sys.exit(1)
print("ALL V2 SMOKE TESTS PASSED")
