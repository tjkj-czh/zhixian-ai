"""Refresh Token 并发轮换 · 真实 PostgreSQL 测试（任务书 4.3）。

覆盖：
- 旧 Refresh Token 不能产生多个有效后继凭证
- 正常并发刷新（多标签页）符合会话策略，不误撤销全部会话
- 已撤销 / 停用 / 退出并发不会重新激活
- 跨账号、跨租户会话隔离
全部使用真实 PostgreSQL 行锁，无 mock、无伪造响应。
"""
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.api.v1.auth import COOKIE_PATH
from app.core.config import settings
from app.core.security import create_refresh_token, decode_token
from app.domain.models import AuthSession, User

API = "/api/v1"
COOKIE = settings.REFRESH_COOKIE_NAME


def uname(prefix="rc"):
    return f"{prefix}{uuid.uuid4().hex[:10]}"


def reg(c, password="secret123"):
    r = c.post(f"{API}/auth/register", json={"username": uname(), "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def refresh_cookie(c):
    return c.cookies.get(COOKIE)


@pytest.mark.pg
def test_old_token_cannot_produce_multiple_successors(fresh_client, db):
    """同一旧凭证被顺序重放两次，至多一个有效后继；第二次判泄露撤销全部。"""
    data = reg(fresh_client)
    old = refresh_cookie(fresh_client)
    assert old

    r1 = fresh_client.post(f"{API}/auth/refresh")
    assert r1.status_code == 200, r1.text
    succ1 = refresh_cookie(fresh_client)
    assert succ1 and succ1 != old

    # 用旧凭证再请求：arrived > last_used → 判为泄露，撤销全部会话
    r2 = fresh_client.post(f"{API}/auth/refresh", cookies={COOKIE: old})
    assert r2.status_code == 401
    assert fresh_client.get(f"{API}/auth/me", headers=auth(r1.json()["token"])).status_code == 401
    assert fresh_client.get(f"{API}/auth/me", headers=auth(data["token"])).status_code == 401


@pytest.mark.pg
def test_concurrent_refresh_produces_single_valid_successor(fresh_client, db):
    """多标签页并发用同一 Refresh Token：只有一个产生后继，全部会话保持有效。"""
    from app.main import app

    data = reg(fresh_client)
    old = refresh_cookie(fresh_client)
    assert old

    barrier = threading.Barrier(8)
    results = []

    def worker():
        # 独立 Cookie 罐，全部预置同一个旧凭证（模拟多标签页同时刷新）
        with TestClient(app) as c:
            c.cookies.set(COOKIE, old, domain="testserver.local", path=COOKIE_PATH)
            barrier.wait(timeout=15)
            r = c.post(f"{API}/auth/refresh")
            issued = r.cookies.get(COOKIE)
            results.append((r.status_code, issued, r.json().get("token")))

    with ThreadPoolExecutor(8) as workers:
        calls = [workers.submit(worker) for _ in range(8)]
        for call in calls:
            call.result(timeout=30)

    oks = [x for x in results if x[0] == 200]
    # 至少一个成功；所有成功响应不得产生多个不同的新 Refresh Token 后继
    assert oks, [status for status, _, _ in results]
    issued = [cookie for _, cookie, _ in oks if cookie]
    assert len(issued) == 1, "并发刷新必须只返回一次新 Cookie"
    assert issued[0] != old

    # 任何成功返回的 Access Token 都仍可用 → 没有误撤销会话
    for _, _, access in oks:
        assert fresh_client.get(f"{API}/auth/me", headers=auth(access)).status_code == 200
    # 原始会话仍有效
    assert fresh_client.get(f"{API}/auth/me", headers=auth(data["token"])).status_code == 200


@pytest.mark.pg
def test_revoked_session_cannot_refresh(fresh_client, db):
    data = reg(fresh_client)
    old = refresh_cookie(fresh_client)
    assert fresh_client.post(f"{API}/auth/logout", headers=auth(data["token"])).status_code == 200
    r = fresh_client.post(f"{API}/auth/refresh", cookies={COOKIE: old})
    assert r.status_code == 401


@pytest.mark.pg
def test_disabled_account_cannot_refresh(fresh_client, db):
    data = reg(fresh_client)
    old = refresh_cookie(fresh_client)
    user = db.get(User, data["user"]["id"])
    user.is_active = False
    db.commit()
    r = fresh_client.post(f"{API}/auth/refresh", cookies={COOKIE: old})
    assert r.status_code == 403


@pytest.mark.pg
def test_logout_and_refresh_concurrency_does_not_revive(fresh_client, db):
    """退出与刷新并发：已撤销会话不会被刷新重新激活。"""
    from app.main import app

    data = reg(fresh_client)
    old = refresh_cookie(fresh_client)
    barrier = threading.Barrier(2)
    outcome = {}

    def do_logout():
        with TestClient(app) as c:
            barrier.wait(timeout=15)
            outcome["logout"] = c.post(
                f"{API}/auth/logout", headers=auth(data["token"])).status_code

    def do_refresh():
        with TestClient(app) as c:
            c.cookies.set(COOKIE, old, domain="testserver.local", path=COOKIE_PATH)
            barrier.wait(timeout=15)
            outcome["refresh"] = c.post(f"{API}/auth/refresh").status_code

    with ThreadPoolExecutor(2) as workers:
        calls = [workers.submit(do_logout), workers.submit(do_refresh)]
        for call in calls:
            call.result(timeout=30)

    assert outcome["logout"] == 200
    # 无论刷新先后，最终会话必须处于撤销态
    db.expire_all()
    session = db.get(AuthSession, decode_token(data["token"], "access")["sid"])
    assert session.revoked_at is not None


@pytest.mark.pg
def test_cross_account_and_tenant_session_isolation(fresh_client, db):
    """账号 A 的 Refresh Token 不能刷新账号 B / 跨租户的会话。"""
    a = reg(fresh_client)
    a_cookie = refresh_cookie(fresh_client)

    # 独立 Cookie 罐注册账号 B
    from app.main import app
    with TestClient(app) as cb:
        b = reg(cb)
        b_cookie = refresh_cookie(cb)
        assert a_cookie != b_cookie
        assert a["user"]["tenant_id"] != b["user"]["tenant_id"]

        # 把 A 的 refresh token 塞进 B 的会话上下文：token 的 sub/tid 与 B 会话不符
        # 构造：用 A 的 token 去刷新一个 sid 属于 B 的凭证（篡改 payload 需重签名）
        # 这里用真实 JWT 的 sub/tid 校验：直接把 A 的凭证当作 B 的 cookie 使用，
        # 服务端按 token 内 sid 定位到 A 会话本身，属于合法；真正要防的是
        # 「sid 属于 A 但 sub/tid 被替换」——用 security 工具签一个错配 token 验证。
        mismatch, _ = create_refresh_token(
            b["user"]["id"], decode_token(a_cookie, "refresh")["sid"],
            b["user"]["role"], b["user"]["tenant_id"])
        r = cb.post(f"{API}/auth/refresh", cookies={COOKIE: mismatch})
        assert r.status_code == 401, r.text
