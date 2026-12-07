"""第三阶段 PostgreSQL 集成测试：真实事务、行锁、文件/DB 一致性、租户隔离。

这些用例只在真实 PostgreSQL 上执行（conftest 已强制 PG），专门覆盖 SQLite
无法验证的行为：`SELECT ... FOR UPDATE` 行锁、并发下的画像数量上限、
外键约束下的删除顺序、清理任务落库与补偿重试、跨租户资源权限。
"""
from __future__ import annotations

import hashlib
import io
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.api.v1 import voice as voice_api
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.domain.models import StorageCleanupTask, User, VoiceProfile, VoiceSample
from app.gateways.storage import storage
from app.main import app

pytestmark = pytest.mark.skipif(
    not settings.is_postgres, reason="需要真实 PostgreSQL（行锁/外键/并发语义）")

API = "/api/v1"


def _wav(seconds: float = 4.0, f0: float = 196.0, sr: int = 22050) -> bytes:
    n = int(sr * seconds)
    t = np.arange(n) / sr
    f = f0 * (1 + 0.01 * np.sin(2 * np.pi * 5 * t))
    phase = 2 * np.pi * np.cumsum(f) / sr
    x = (0.35 * np.sin(phase) + 0.18 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase))
    x = x * np.minimum(1.0, t / 0.4)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def _register(client, tag: str = "pg"):
    name = "pg_" + tag + "_" + uuid.uuid4().hex[:10]
    r = client.post(f"{API}/auth/register", json={"username": name, "password": "Postgres!123"})
    assert r.status_code == 200, r.text
    d = r.json()
    return name, d["token"], d["user"]


def _auth(token):
    return {"Authorization": "Bearer " + token}


def _upload(client, token, data=None, name="PG 声色"):
    return client.post(f"{API}/voice/upload",
                       files={"audio": ("v.wav", data if data is not None else _wav(), "audio/wav")},
                       data={"name": name}, headers=_auth(token))


def _hits(n: int = 6):
    return [{"midi": 55 + i, "hz": 440 * 2 ** ((55 + i - 69) / 12),
             "confidence": 0.87, "duration": 0.6, "deviation_cents": 7.0}
            for i in range(n)]


def test_pg_schema_has_voice_contract_columns():
    insp = inspect(engine)
    cols = {c["name"] for c in insp.get_columns("voice_profile")}
    for required in ("profile_version", "measurement_source", "algorithm_version",
                     "data_quality", "consent_scope", "assessed_at"):
        assert required in cols, f"voice_profile 缺少契约列 {required}"
    assert "storage_cleanup_task" in insp.get_table_names()
    task_cols = {c["name"] for c in insp.get_columns("storage_cleanup_task")}
    for required in ("storage_key", "status", "attempts", "last_error", "reason"):
        assert required in task_cols, f"清理任务表缺少 {required}"


def test_profile_limit_covers_both_creation_paths(client, monkeypatch):
    monkeypatch.setattr(voice_api, "MAX_PROFILES", 2)
    _, token, user = _register(client, "limit")

    r1 = _upload(client, token)
    assert r1.status_code == 200, r1.text
    r2 = client.post(f"{API}/voice/range-test",
                     json={"mode": "manual_assessment", "notes": [48, 55, 60, 64, 67],
                           "name": "人工"}, headers=_auth(token))
    assert r2.status_code == 200, r2.text
    r3 = client.post(f"{API}/voice/range-test",
                     json={"mode": "live_pitch_test", "hits": _hits(), "name": "超限"},
                     headers=_auth(token))
    assert r3.status_code == 400 and "上限" in r3.text, r3.text
    r4 = _upload(client, token, data=_wav(f0=220.0))
    assert r4.status_code == 400, r4.text

    with SessionLocal() as db:
        count = db.query(VoiceProfile).filter_by(user_id=user["id"]).count()
    assert count == 2


def test_concurrent_creation_cannot_bypass_limit(client, monkeypatch):
    """并发下发 6 个创建请求，行锁保证最终不超过上限（SQLite 无法验证）。"""
    monkeypatch.setattr(voice_api, "MAX_PROFILES", 2)
    _, token, user = _register(client, "race")

    def one(i):
        with TestClient(app) as c:
            return c.post(f"{API}/voice/range-test",
                          json={"mode": "manual_assessment",
                                "notes": [48 + i, 55 + i, 60 + i], "name": f"并发{i}"},
                          headers=_auth(token)).status_code

    with ThreadPoolExecutor(max_workers=6) as ex:
        codes = list(ex.map(one, range(6)))
    assert codes.count(200) == 2, codes
    assert all(c in (200, 400) for c in codes), codes
    with SessionLocal() as db:
        assert db.query(VoiceProfile).filter_by(user_id=user["id"]).count() == 2


def test_upload_file_and_db_are_consistent(client):
    _, token, user = _register(client, "file")
    data = _wav()
    r = _upload(client, token, data=data, name="一致性")
    assert r.status_code == 200, r.text
    pid = r.json()["profile"]["id"]

    with SessionLocal() as db:
        sample = db.query(VoiceSample).filter_by(profile_id=pid).one()
        key = sample.storage_key
        assert sample.sha256 == hashlib.sha256(data).hexdigest()
        assert sample.user_id == user["id"]
        assert storage.path(key).read_bytes() == data
        assert db.query(VoiceProfile).filter_by(id=pid).one().tenant_id

    dele = client.delete(f"{API}/voice/profiles/{pid}", headers=_auth(token))
    assert dele.status_code == 200, dele.text
    assert dele.json()["files"]["pending_cleanup"] == 0, dele.text
    assert not storage.path(key).exists(), "删除画像后音频文件应被清理"
    with SessionLocal() as db:
        assert db.query(VoiceSample).filter_by(profile_id=pid).count() == 0
        assert db.query(VoiceProfile).filter_by(id=pid).count() == 0


def test_concurrent_duplicate_uploads_create_only_one_profile(client):
    _, token, user = _register(client, "same_audio")
    audio = _wav()

    def upload():
        with TestClient(app) as request_client:
            return _upload(request_client, token, data=audio).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(upload) for _ in range(2)]
        assert sorted(result.result() for result in results) == [200, 409]

    with SessionLocal() as db:
        assert db.query(VoiceSample).filter_by(user_id=user["id"]).count() == 1
        assert db.query(VoiceProfile).filter_by(user_id=user["id"]).count() == 1


def test_delete_failure_is_recorded_and_retryable(client, monkeypatch):
    _, token, _ = _register(client, "cleanup")
    r = _upload(client, token, name="清理")
    assert r.status_code == 200, r.text
    pid = r.json()["profile"]["id"]
    with SessionLocal() as db:
        key = db.query(VoiceSample).filter_by(profile_id=pid).one().storage_key

    # 模拟底层存储删除失败：异常不得被吞掉，必须落一条待处理任务
    def boom(_key):
        raise OSError("simulated storage failure")

    original_delete = voice_api.storage.delete
    monkeypatch.setattr(voice_api.storage, "delete", boom)
    dele = client.delete(f"{API}/voice/profiles/{pid}", headers=_auth(token))
    assert dele.status_code == 200, dele.text
    assert dele.json()["files"]["pending_cleanup"] == 1, dele.text
    with SessionLocal() as db:
        tasks = db.query(StorageCleanupTask).filter_by(storage_key=key).all()
        assert len(tasks) == 1
        assert tasks[0].status == "pending"
        assert "simulated storage failure" in (tasks[0].last_error or "")
    # 普通用户无权触发重试（权限收敛）
    assert client.post(f"{API}/voice/maintenance/cleanup/retry",
                       headers=_auth(token)).status_code == 403

    # 存储恢复后，管理员接口可重试（直接驱动同一逻辑，避免依赖第一/二阶段角色分配）
    monkeypatch.setattr(voice_api.storage, "delete", original_delete)
    with SessionLocal() as db:
        # 提升为管理员后走正式重试接口
        db.query(User).filter(User.id == tasks[0].user_id).update({"role": "admin"})
        db.commit()
    retry = client.post(f"{API}/voice/maintenance/cleanup/retry", headers=_auth(token))
    assert retry.status_code == 200, retry.text
    assert not storage.path(key).exists()
    with SessionLocal() as db:
        assert db.query(StorageCleanupTask).filter_by(storage_key=key).one().status == "done"


def test_cross_tenant_resource_isolation(client):
    _, ta, ua = _register(client, "tenantA")
    _, tb, ub = _register(client, "tenantB")
    r = _upload(client, ta, name="A 的声色")
    assert r.status_code == 200, r.text
    pid = r.json()["profile"]["id"]

    assert client.get(f"{API}/voice/profiles", headers=_auth(tb)).json()["profiles"] == []
    for method, path in (("get", f"{API}/voice/profiles/{pid}"),
                         ("delete", f"{API}/voice/profiles/{pid}"),
                         ("get", f"{API}/voice/profiles/{pid}/recommend")):
        resp = getattr(client, method)(path, headers=_auth(tb))
        assert resp.status_code == 404, (method, path, resp.status_code, resp.text)
    assert client.get(f"{API}/voice/profiles/{pid}", headers=_auth(ta)).status_code == 200


def test_invalid_or_forged_session_cannot_write(client):
    with SessionLocal() as db:
        before = db.query(VoiceProfile).count()
    assert client.get(f"{API}/voice/profiles",
                      headers=_auth("not-a-real-token")).status_code == 401
    assert client.post(f"{API}/voice/range-test",
                       json={"mode": "manual_assessment", "notes": [48, 60]},
                       headers=_auth("not-a-real-token")).status_code == 401
    # 伪造会话不得写入任何画像
    with SessionLocal() as db_after:
        assert db_after.query(VoiceProfile).count() == before
