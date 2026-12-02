# -*- coding: utf-8 -*-
"""用真实 PostgreSQL 验证连接/建表/CRUD。"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 真实数据库密码只允许放在 backend/.env（已被 .gitignore 排除），禁止硬编码进代码。
# 运行前确保 backend/.env 里配置了 DATABASE_URL；未配置时沿用 config.py 的本地占位值。
os.environ["STORAGE_ROOT"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storage")

from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.core.database import engine
from sqlalchemy import text

print("DATABASE_URL:", settings.DATABASE_URL.split("@")[-1])
with engine.connect() as conn:
    print("PG_VERSION:", conn.execute(text("SELECT version();")).scalar()[:60])

results = []
def check(name, resp, expect=200):
    ok = resp.status_code == expect
    results.append((name, ok))
    print(f"[{'OK' if ok else 'FAIL'}] {name}: {resp.status_code}")
    if not ok:
        print("   ", resp.text[:400])
    return resp.json() if resp.headers.get("content-type", "").startswith("application/json") else None

with TestClient(app) as c:
    check("health", c.get("/api/health"))
    r = check("register", c.post("/api/v1/auth/register", json={
        "username": "demo", "password": "123456", "display_name": "体验账号"}), 200)
    if r is None:
        # 可能已存在，走登录
        r = check("login existing", c.post("/api/v1/auth/login", json={
            "username": "demo", "password": "123456"}))
    token = r["token"]
    H = {"Authorization": f"Bearer {token}"}
    check("me", c.get("/api/v1/auth/me", headers=H))
    r = check("range test", c.post("/api/v1/voice/range-test", headers=H, json={
        "name": "测试音域", "hits": [55, 57, 59, 60, 62, 64, 67, 69, 71, 72]}))
    pid = r["profile"]["id"]
    r = check("compose", c.post("/api/v1/projects/compose", headers=H, json={
        "topic": "思乡", "clues": "中秋夜想起母亲", "style": "民谣", "bpm": 82,
        "voice_profile_id": pid}))
    if r:
        check("projects", c.get("/api/v1/projects", headers=H))
        check("audio", c.get(f"/api/v1/projects/{r['id']}/audio", headers=H))

with engine.connect() as conn:
    tables = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")).scalars().all()
    print("TABLES:", ", ".join(tables))

passed = sum(1 for _, ok in results if ok)
print(f"RESULT: {passed}/{len(results)} passed (PostgreSQL)")
