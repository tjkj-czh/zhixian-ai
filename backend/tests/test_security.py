"""认证与授权安全测试：覆盖提示词要求的核心缺陷场景。"""
import uuid

import pytest
from jose import jwt
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.security import create_access_token, decode_token
from app.domain.models import (
    AuditLog, AuthSession, MusicAsset, MusicProject, QuotaAccount, Tenant, User, uid,
)
from app.gateways import storage

API = "/api/v1"


def uname(prefix="u"):
    return f"{prefix}{uuid.uuid4().hex[:10]}"


def reg(c, username=None, password="secret123", **extra):
    return c.post(f"{API}/auth/register",
                  json={"username": username or uname(), "password": password, **extra})


def login(c, username, password="secret123"):
    return c.post(f"{API}/auth/login", json={"username": username, "password": password})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_username_is_normalized_and_login_is_case_insensitive(fresh_client):
    name = "MixedCase" + uuid.uuid4().hex[:6]
    r = reg(fresh_client, name)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == name.lower()

    assert login(fresh_client, name.upper()).status_code == 200
    assert login(fresh_client, f"  {name}  ").status_code == 200


def test_duplicate_username_is_case_insensitive(fresh_client):
    name = "Dup" + uuid.uuid4().hex[:8]
    assert reg(fresh_client, name).status_code == 200
    resp = reg(fresh_client, name.upper())
    assert resp.status_code == 409, resp.text


def test_failed_register_rolls_back_tenant_user_and_quota(fresh_client, db):
    name = "Roll" + uuid.uuid4().hex[:8]
    assert reg(fresh_client, name).status_code == 200
    tenants_before = db.query(Tenant).count()
    users_before = db.query(User).count()
    quotas_before = db.query(QuotaAccount).count()

    assert reg(fresh_client, name.upper()).status_code == 409
    db.expire_all()
    assert db.query(Tenant).count() == tenants_before
    assert db.query(User).count() == users_before
    assert db.query(QuotaAccount).count() == quotas_before


@pytest.mark.parametrize("password", ["abcdefgh", "12345678", "a1", "a1" + "x" * 200])
def test_password_policy_rejects_weak_or_overlong(fresh_client, password):
    r = reg(fresh_client, password=password)
    assert r.status_code == 422, r.text


def test_long_password_is_not_truncated_by_bcrypt(fresh_client):
    # bcrypt 只取前 72 字节；bcrypt_sha256 预哈希后，后段差异必须仍然生效
    base = "A1" + "x" * 70
    name = uname("long")
    assert reg(fresh_client, name, base + "TAIL-A").status_code == 200
    assert login(fresh_client, name, base + "TAIL-B").status_code == 401
    assert login(fresh_client, name, base + "TAIL-A").status_code == 200


def test_expired_access_token_rejected(fresh_client):
    name = uname("exp")
    data = reg(fresh_client, name).json()
    sid = decode_token(data["token"])["sid"]
    expired, _ = create_access_token(data["user"]["id"], sid, "user",
                                     data["user"]["tenant_id"], minutes=-1)
    r = fresh_client.get(f"{API}/auth/me", headers=auth(expired))
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "token_expired"


def test_invalid_signature_rejected(fresh_client):
    name = uname("sig")
    token = reg(fresh_client, name).json()["token"]
    forged = token[:-6] + ("aaaaaa" if not token.endswith("aaaaaa") else "bbbbbb")
    r = fresh_client.get(f"{API}/auth/me", headers=auth(forged))
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "token_invalid"


def test_refresh_rotation_and_reuse_detection(fresh_client):
    name = uname("rot")
    data = reg(fresh_client, name).json()
    old_refresh = fresh_client.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert old_refresh

    r = fresh_client.post(f"{API}/auth/refresh")
    assert r.status_code == 200, r.text
    new_refresh = fresh_client.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert new_refresh and new_refresh != old_refresh
    rotated_access = r.json()["token"]
    assert fresh_client.get(f"{API}/auth/me", headers=auth(rotated_access)).status_code == 200

    # 旧 Refresh Token 复用 → 判定泄露，撤销全部会话
    reuse = fresh_client.post(f"{API}/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: old_refresh})
    assert reuse.status_code == 401
    assert reuse.json()["detail"] == "登录状态异常，请重新登录"
    assert fresh_client.get(f"{API}/auth/me", headers=auth(rotated_access)).status_code == 401
    assert fresh_client.get(f"{API}/auth/me", headers=auth(data["token"])).status_code == 401


def test_logout_invalidates_old_access_token(fresh_client):
    data = reg(fresh_client, uname("out")).json()
    assert fresh_client.get(f"{API}/auth/me", headers=auth(data["token"])).status_code == 200
    assert fresh_client.post(f"{API}/auth/logout", headers=auth(data["token"])).status_code == 200
    r = fresh_client.get(f"{API}/auth/me", headers=auth(data["token"]))
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "session_revoked"


def test_disabled_account_invalidates_existing_token(fresh_client, db):
    data = reg(fresh_client, uname("off")).json()
    user = db.get(User, data["user"]["id"])
    user.is_active = False
    db.commit()

    r = fresh_client.get(f"{API}/auth/me", headers=auth(data["token"]))
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "account_disabled"
    assert login(fresh_client, data["user"]["username"]).status_code == 403


def test_normal_user_cannot_access_admin(fresh_client):
    token = reg(fresh_client, uname("normal")).json()["token"]
    r = fresh_client.get(f"{API}/admin/overview", headers=auth(token))
    assert r.status_code == 403


def test_disabled_admin_loses_admin_access(fresh_client, db):
    name = uname("admin")
    data = reg(fresh_client, name).json()
    user = db.get(User, data["user"]["id"])
    user.role = "admin"
    db.commit()
    assert fresh_client.get(f"{API}/admin/overview", headers=auth(data["token"])).status_code == 200

    user.is_active = False
    db.commit()
    fresh_db = db
    fresh_db.expire_all()
    r = fresh_client.get(f"{API}/admin/overview", headers=auth(data["token"]))
    assert r.status_code == 403


def test_admin_cannot_disable_self(fresh_client, db):
    name = uname("selfadmin")
    data = reg(fresh_client, name).json()
    user = db.get(User, data["user"]["id"])
    user.role = "admin"
    db.commit()
    r = fresh_client.post(f"{API}/admin/users/{user.id}/toggle", headers=auth(data["token"]))
    assert r.status_code == 400


def test_projects_and_sessions_isolated_between_users(fresh_client, db):
    a = reg(fresh_client, uname("a")).json()
    b = reg(fresh_client, uname("b")).json()

    project = MusicProject(id=uid(), tenant_id=a["user"]["tenant_id"], user_id=a["user"]["id"],
                           title="A 的作品", topic="风景", status="draft")
    db.add(project)
    db.commit()

    assert fresh_client.get(f"{API}/projects", headers=auth(b["token"])).json()["projects"] == []
    assert fresh_client.get(f"{API}/projects/{project.id}", headers=auth(b["token"])).status_code == 404
    assert fresh_client.get(f"{API}/projects/{project.id}/audio",
                            headers=auth(b["token"])).status_code == 404
    assert fresh_client.delete(f"{API}/projects/{project.id}",
                               headers=auth(b["token"])).status_code == 404
    assert fresh_client.get(f"{API}/projects/{project.id}",
                            headers=auth(a["token"])).status_code == 200


def test_audio_asset_requires_ownership(fresh_client, db):
    a = reg(fresh_client, uname("own")).json()
    b = reg(fresh_client, uname("other")).json()
    project = MusicProject(id=uid(), tenant_id=a["user"]["tenant_id"], user_id=a["user"]["id"],
                           title="A 的音频", topic="风景", status="ready")
    db.add(project)
    db.flush()
    key = storage.save(b"RIFF0000WAVEfmt ", "test-assets", ".wav")
    db.add(MusicAsset(id=uid(), tenant_id=a["user"]["tenant_id"], project_id=project.id,
                      kind="audio", storage_key=key, size_bytes=16))
    db.commit()

    assert fresh_client.get(f"{API}/assets/{key}", headers=auth(b["token"])).status_code == 403
    assert fresh_client.get(f"{API}/assets/{key}", headers=auth(a["token"])).status_code == 200
    # 未登记的存储键不得直接放行
    ghost = storage.save(b"secret", "test-assets", ".wav")
    assert fresh_client.get(f"{API}/assets/{ghost}", headers=auth(a["token"])).status_code == 404


def test_login_rate_limit_blocks_after_repeated_failures(fresh_client):
    name = uname("limit")
    assert reg(fresh_client, name).status_code == 200
    codes = [login(fresh_client, name, "wrongpass1").status_code for _ in range(settings.LOGIN_MAX_ATTEMPTS)]
    assert 429 in codes
    blocked = login(fresh_client, name, "secret123")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    # 正确口令在锁定期内同样被拒绝，防止暴力枚举
    assert login(fresh_client, name, "secret123").status_code == 429


def test_auth_events_are_audited(fresh_client, db):
    name = uname("audit")
    assert reg(fresh_client, name).status_code == 200
    assert login(fresh_client, name, "wrongpass1").status_code == 401
    actions = {row[0] for row in db.query(AuditLog.action).all()}
    assert {"auth.register", "auth.login_failed"} <= actions


def test_production_config_rejects_weak_settings():
    with pytest.raises(ValidationError) as exc:
        Settings(ENV="production", DEBUG=True, SECRET_KEY="short",
                 DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/x",
                 CORS_ORIGINS=["*"])
    message = str(exc.value)
    assert "SECRET_KEY" in message and "DEBUG" in message and "CORS" in message


def test_production_config_accepts_hardened_settings():
    cfg = Settings(
        ENV="production", DEBUG=False,
        SECRET_KEY="x" * 48,
        DATABASE_URL="postgresql+psycopg://zhixian:Str0ng-Pass@db:5432/zhixian",
        CORS_ORIGINS=["https://music.example.com"],
        COOKIE_SECURE=True,
    )
    assert cfg.is_production and cfg.cookie_secure


@pytest.mark.pg
def test_concurrent_duplicate_registration_on_postgres():
    """真实 PostgreSQL 并发注册：唯一索引兜底，只能成功一个。"""
    import threading
    from fastapi.testclient import TestClient
    from app.main import app

    name = uname("race")
    results = []

    def worker():
        with TestClient(app) as c:
            results.append(reg(c, name).status_code)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == [200, 409, 409, 409], results
