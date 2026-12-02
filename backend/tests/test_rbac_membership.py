"""标准 RBAC / 登录操作日志 / 会员体系测试（真实 PostgreSQL）。

重点验证：权限来自服务端 sys_user_role → sys_role_menu，不信任本地缓存；
私有数据严格按 user_id / tenant_id 隔离；账号与角色变更即时生效。
"""
import uuid

from app.core.rbac import set_user_roles
from app.domain.models import (
    LoginLog, MemberLevel, MemberOrder, MemberSubscription, Menu, OperLog,
    QuotaAccount, Role, RoleMenu, User, UserRole,
)

API = "/api/v1"


def uname(prefix="rb"):
    return f"{prefix}{uuid.uuid4().hex[:10]}"


def reg(c, username=None, password="secret123"):
    return c.post(f"{API}/auth/register",
                  json={"username": username or uname(), "password": password})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def admin_token(c, db):
    """注册后提升为管理员：同时同步 sys_user.role 与 sys_user_role。"""
    r = reg(c, uname("adm"))
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    user = db.get(User, r.json()["user"]["id"])
    user.role = "admin"
    set_user_roles(db, user.id, user.tenant_id, ["admin"])
    db.commit()
    return token, user.id, user.tenant_id


def test_standard_tables_are_seeded(db):
    assert db.query(Role).count() >= 4
    assert db.query(Menu).count() >= 20
    assert db.query(RoleMenu).count() > 0
    assert db.query(MemberLevel).count() >= 3
    assert db.query(Role).filter(Role.code == "super_admin").first() is not None
    assert db.query(Menu).filter(Menu.code == "admin:user:toggle").first() is not None


def test_register_grants_user_role_and_free_membership(fresh_client, db):
    r = reg(fresh_client)
    assert r.status_code == 200, r.text
    uid_ = r.json()["user"]["id"]
    assert db.query(UserRole).filter(UserRole.user_id == uid_).count() >= 1
    sub = db.query(MemberSubscription).filter(
        MemberSubscription.user_id == uid_,
        MemberSubscription.status == "active",
    ).first()
    assert sub is not None
    level = db.get(MemberLevel, sub.level_id)
    assert level.code == "free"


def test_me_returns_server_side_permissions(fresh_client):
    r = reg(fresh_client)
    resp = fresh_client.get(f"{API}/auth/me", headers=auth(r.json()["token"]))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "user" in body["roles"]
    assert "user:home" in body["menus"]
    assert body["permissions"]  # 非空，来自 sys_role_menu


def test_normal_user_denied_admin_endpoints(fresh_client):
    token = reg(fresh_client).json()["token"]
    for path in ("/admin/roles", "/admin/menus", "/admin/login-logs",
                 "/admin/oper-logs", "/admin/members/orders"):
        resp = fresh_client.get(f"{API}{path}", headers=auth(token))
        assert resp.status_code == 403, (path, resp.status_code, resp.text)


def test_admin_can_read_standard_tables(fresh_client, db):
    token, _, _ = admin_token(fresh_client, db)
    for path in ("/admin/roles", "/admin/menus", "/admin/login-logs",
                 "/admin/oper-logs", "/admin/members/levels"):
        resp = fresh_client.get(f"{API}{path}", headers=auth(token))
        assert resp.status_code == 200, (path, resp.text)
    roles = fresh_client.get(f"{API}/admin/roles", headers=auth(token)).json()["roles"]
    assert {x["code"] for x in roles} >= {"super_admin", "admin", "user", "member"}


def test_permission_point_blocks_normal_user(fresh_client, db):
    victim = reg(fresh_client).json()["user"]["id"]
    token = reg(fresh_client).json()["token"]
    resp = fresh_client.post(
        f"{API}/admin/members/users/{victim}/level",
        json={"level_code": "pro"}, headers=auth(token))
    assert resp.status_code == 403, resp.text


def test_role_change_takes_effect_without_relogin(fresh_client, db):
    """权限实时由服务端解析：旧 Access Token 在角色变更后立即生效。"""
    r = reg(fresh_client)
    token, uid_ = r.json()["token"], r.json()["user"]["id"]
    assert fresh_client.get(f"{API}/admin/roles", headers=auth(token)).status_code == 403

    admin_t, _, _ = admin_token(fresh_client, db)
    resp = fresh_client.post(f"{API}/admin/users/{uid_}/roles",
                             json={"roles": ["admin"]}, headers=auth(admin_t))
    assert resp.status_code == 200, resp.text
    assert fresh_client.get(f"{API}/admin/roles", headers=auth(token)).status_code == 200


def test_role_change_refreshes_permissions_in_me(fresh_client, db):
    r = reg(fresh_client)
    token, uid_ = r.json()["token"], r.json()["user"]["id"]
    before = fresh_client.get(f"{API}/auth/me", headers=auth(token)).json()["menus"]
    assert "user:membership" not in before

    admin_t, _, _ = admin_token(fresh_client, db)
    assert fresh_client.post(f"{API}/admin/users/{uid_}/roles",
                             json={"roles": ["member"]},
                             headers=auth(admin_t)).status_code == 200
    after = fresh_client.get(f"{API}/auth/me", headers=auth(token)).json()["menus"]
    assert "user:membership" in after


def test_login_logs_record_success_and_failure(fresh_client, db):
    name = uname("log")
    assert reg(fresh_client, name).status_code == 200
    assert fresh_client.post(f"{API}/auth/login",
                             json={"username": name, "password": "wrong-pass-1"}).status_code in (401, 429)
    rows = db.query(LoginLog).filter(LoginLog.username == name).all()
    assert {x.status for x in rows} >= {"success", "failed"}
    assert all(x.ip for x in rows)


def test_oper_logs_record_api_requests(fresh_client, db):
    token = reg(fresh_client).json()["token"]
    assert fresh_client.get(f"{API}/auth/me", headers=auth(token)).status_code == 200
    assert db.query(OperLog).filter(OperLog.path == f"{API}/auth/me").count() >= 1
    entry = db.query(OperLog).filter(OperLog.path == f"{API}/auth/me") \
        .order_by(OperLog.created_at.desc()).first()
    assert entry.status_code == 200 and entry.success is True


def test_member_order_flow_and_cross_user_isolation(fresh_client, db):
    a = reg(fresh_client).json()
    b = reg(fresh_client).json()
    levels = fresh_client.get(f"{API}/membership/levels",
                              headers=auth(a["token"])).json()["levels"]
    pro = next(x for x in levels if x["code"] == "pro")
    created = fresh_client.post(f"{API}/membership/orders", json={"level_id": pro["id"]},
                                headers=auth(a["token"]))
    assert created.status_code == 200, created.text
    order_id = created.json()["id"]

    mine = fresh_client.get(f"{API}/membership/orders", headers=auth(b["token"])).json()["orders"]
    assert all(x["id"] != order_id for x in mine)
    resp = fresh_client.post(f"{API}/membership/orders/{order_id}/cancel",
                             headers=auth(b["token"]))
    assert resp.status_code == 404, resp.text


def test_order_confirm_requires_admin_then_activates(fresh_client, db):
    user = reg(fresh_client).json()
    levels = fresh_client.get(f"{API}/membership/levels",
                              headers=auth(user["token"])).json()["levels"]
    pro = next(x for x in levels if x["code"] == "pro")
    order_id = fresh_client.post(f"{API}/membership/orders",
                                 json={"level_id": pro["id"]},
                                 headers=auth(user["token"])).json()["id"]
    assert fresh_client.post(f"{API}/admin/members/orders/{order_id}/confirm",
                             headers=auth(user["token"])).status_code == 403

    admin_t, _, _ = admin_token(fresh_client, db)
    quota_before = db.query(QuotaAccount).filter(
        QuotaAccount.user_id == user["user"]["id"]).first().balance
    resp = fresh_client.post(f"{API}/admin/members/orders/{order_id}/confirm",
                             headers=auth(admin_t))
    assert resp.status_code == 200, resp.text

    me = fresh_client.get(f"{API}/membership/me", headers=auth(user["token"])).json()
    assert me["subscription"]["level_code"] == "pro"
    db.expire_all()
    quota_after = db.query(QuotaAccount).filter(
        QuotaAccount.user_id == user["user"]["id"]).first().balance
    assert quota_after > quota_before


def test_order_confirm_is_idempotent(fresh_client, db):
    user = reg(fresh_client).json()
    levels = fresh_client.get(f"{API}/membership/levels",
                              headers=auth(user["token"])).json()["levels"]
    pro = next(x for x in levels if x["code"] == "pro")
    order_id = fresh_client.post(f"{API}/membership/orders",
                                 json={"level_id": pro["id"]},
                                 headers=auth(user["token"])).json()["id"]
    admin_t, _, _ = admin_token(fresh_client, db)
    url = f"{API}/admin/members/orders/{order_id}/confirm"
    assert fresh_client.post(url, headers=auth(admin_t)).status_code == 200
    assert fresh_client.post(url, headers=auth(admin_t)).status_code == 200
    db.expire_all()
    assert db.query(QuotaAccount).filter(
        QuotaAccount.user_id == user["user"]["id"]).first().balance == 10000 + pro["quota_tokens"]


def test_admin_adjusts_member_level(fresh_client, db):
    user = reg(fresh_client).json()
    admin_t, _, _ = admin_token(fresh_client, db)
    resp = fresh_client.post(
        f"{API}/admin/members/users/{user['user']['id']}/level",
        json={"level_code": "studio"}, headers=auth(admin_t))
    assert resp.status_code == 200, resp.text
    me = fresh_client.get(f"{API}/membership/me", headers=auth(user["token"])).json()
    assert me["subscription"]["level_code"] == "studio"
