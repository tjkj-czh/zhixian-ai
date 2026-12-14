"""标准 RBAC / 登录操作日志 / 会员体系测试（真实 PostgreSQL）。

重点验证：权限来自服务端 sys_user_role → sys_role_menu，不信任本地缓存；
私有数据严格按 user_id / tenant_id 隔离；账号与角色变更即时生效。
"""
import uuid
import subprocess
from concurrent.futures import ThreadPoolExecutor

from app.core.rbac import set_user_roles
from app.domain.models import (
    LoginLog, MemberLevel, MemberOrder, MemberSubscription, Menu, ModelCapability, OperLog,
    QuotaAccount, Role, RoleMenu, Task, User, UserRole, VoiceProfile,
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


def test_model_registry_persists_and_controls_gateway(fresh_client, db, monkeypatch):
    from app.api.v1 import admin
    from app.gateways.llm_gateway import Provider
    from app.gateways.llm_gateway import LLMGateway

    gateway = LLMGateway(use_registry=True)
    gateway.providers.clear()
    gateway.breakers.clear()
    gateway.register(Provider("primary", "https://models.example/v1", "fixture", "deployed"))
    monkeypatch.setattr(admin, "llm_gateway", gateway)
    monkeypatch.setattr(gateway, "_request", lambda provider, *_: (provider.model, {}))

    url = f"{API}/admin/models"
    model_id = "vendor/" + uname("model")
    body = {"model_id": model_id, "priority": 1, "license_id": "Apache-2.0"}
    assert fresh_client.post(url, json=body).status_code == 401
    normal = reg(fresh_client).json()["token"]
    assert fresh_client.post(url, json=body, headers=auth(normal)).status_code == 403
    token, _, _ = admin_token(fresh_client, db)
    headers = auth(token)
    assert fresh_client.post(url, json={}, headers=headers).status_code == 422
    assert fresh_client.post(url, json={**body, "base_url": "https://other.example"}, headers=headers).status_code == 422
    response = fresh_client.post(url, json=body, headers=headers)
    assert response.status_code == 201
    record = response.json()
    assert record["model_id"] == model_id and not record["enabled"]
    assert fresh_client.post(url, json=body, headers=headers).status_code == 409
    assert gateway.chat([], retries=0) == "deployed"

    response = fresh_client.post(url + "/probe", json={"model_id": model_id}, headers=headers)
    assert response.status_code == 200 and response.json()["health"] == "healthy"
    assert gateway.chat([], retries=0) == "deployed"
    assert fresh_client.post(url + "/probe", json={"model_id": "unknown"}, headers=headers).status_code == 404
    assert db.query(ModelCapability).filter_by(model_id="unknown").count() == 0

    response = fresh_client.put(url + "/records/" + record["id"], headers=headers,
                                json={"priority": 1, "enabled": True, "capabilities": ["chat"]})
    assert response.status_code == 200
    assert gateway.chat([], retries=0) == model_id
    assert gateway.chat([], json_object=True, retries=0) == "deployed"
    saved = fresh_client.get(url, headers=headers).json()["models"]
    assert any(row["id"] == record["id"] and row["enabled"] for row in saved)
    for _ in range(2):
        response = fresh_client.post(f"{url}/{model_id}/toggle", json={"enabled": False}, headers=headers)
        assert response.status_code == 200 and not response.json()["enabled"]
    assert gateway.chat([], retries=0) == "deployed"


def test_supplier_discovery_credentials_and_preferred_routing(fresh_client, db, monkeypatch):
    from app.api.v1 import providers
    from app.core.config import settings
    from app.domain.models import LLMProviderConfig
    from app.gateways import llm_gateway as gateway

    monkeypatch.setattr(settings, "LLM_PROVIDER_SECRET", uuid.uuid4().hex)
    headers = auth(admin_token(fresh_client, db)[0])
    normal = auth(reg(fresh_client).json()["token"])
    url = f"{API}/admin/providers"
    key = "test-key-" + uuid.uuid4().hex
    body = {"name": "兼容供应商", "base_url": "https://supplier.example/v1/chat/completions",
            "api_key": key, "model": "vendor/song-text", "json_output": True}
    assert fresh_client.get(url).status_code == 401
    assert fresh_client.post(url, json=body, headers=normal).status_code == 403
    bad = fresh_client.post(url, json={**body, "name": []}, headers=headers)
    assert bad.status_code == 422 and key not in bad.text
    assert fresh_client.post(url, json={**body, "base_url": "http://localhost"}, headers=headers).status_code == 422

    def discover(base, api_key, endpoint, timeout):
        assert base == "https://supplier.example/v1" and api_key == key and endpoint == "/models"
        return 200, {"data": [{"id": "vendor/song-text"}, {"id": "vendor/song-text"}, {"id": "invalid id"}]}

    monkeypatch.setattr(providers, "request_json", discover)
    found = fresh_client.post(url + "/discover", headers=headers,
                              json={field: body[field] for field in ("base_url", "api_key")})
    assert found.json() == {"models": ["vendor/song-text"]}
    monkeypatch.setattr(gateway, "_request", lambda provider, data, timeout: ('{"ok":true}', {}))
    assert fresh_client.post(url + "/test", json=body, headers=headers).json() == {"ok": True}
    created = fresh_client.post(url, json=body, headers=headers)
    assert created.status_code == 201 and key not in created.text
    record = created.json()
    record_url = url + "/" + record["id"]
    encrypted_key = db.get(LLMProviderConfig, record["id"]).encrypted_key
    assert encrypted_key != key and key not in fresh_client.get(url, headers=headers).text
    assert not record["enabled"] and record["base_url"] == "https://supplier.example/v1"
    assert fresh_client.put(record_url, headers=headers,
                            json={**body, "api_key": None, "base_url": "https://other.example/v1"}).status_code == 422

    other = fresh_client.post(url, headers=headers, json={**body, "name": "备用供应商"}).json()["id"]
    for selected in (other, record["id"]):
        assert fresh_client.post(url + "/" + selected + "/use", headers=headers).json()["preferred"]
    routed = gateway._providers()
    assert routed[0].managed_id == record["id"] and routed[0].api_key == key
    assert next(provider for provider in routed if provider.managed_id == other).priority == 110
    image_body = {**body, "name": "封面", "model": "gpt-image-2.6",
                  "base_url": "https://supplier.example/v1/images/generations"}
    image = fresh_client.post(url, json=image_body, headers=headers).json()
    image_url = f"{url}/{image['id']}"
    assert image["capability"] == "image" and not image["json_output"] and not image["enabled"]

    def generate(base, api_key, model, prompt):
        assert base == "https://supplier.example/v1" and api_key == key and model == image["model"]
        return b"validated image"

    monkeypatch.setattr(providers, "generate_image", generate)
    assert fresh_client.post(url + "/test", headers=headers, json={**image_body, "id": image["id"],
                            "api_key": None}).json() == {"ok": True}
    started = fresh_client.post(image_url + "/enable", headers=headers).json()
    assert started["enabled"] and not started["preferred"]
    assert fresh_client.post(image_url + "/use", headers=headers).json()["preferred"]
    assert gateway._providers()[0].managed_id == record["id"]
    assert fresh_client.post(image_url + "/disable", headers=headers).json()["enabled"] is False
    paused = fresh_client.post(image_url + "/disable", headers=headers).json()
    assert not paused["enabled"]
    assert fresh_client.post(image_url + "/enable", headers=headers).json()["enabled"]
    assert gateway._providers()[0].managed_id == record["id"]
    assert fresh_client.delete(image_url, headers=headers).status_code == 204
    assert fresh_client.post(record_url + "/disable", headers=headers).json()["enabled"] is False
    assert fresh_client.delete(record_url, headers=headers).status_code == 204
    assert fresh_client.delete(url + "/" + other, headers=headers).status_code == 204


def test_admin_module_status_endpoints(fresh_client, db):
    token, _, _ = admin_token(fresh_client, db)
    ordinary = reg(fresh_client).json()["token"]
    for page, keys in {"agents": {"sessions", "last_activity"}, "gpu": {"status", "devices"},
                       "rights": {"voice_consents", "model_licenses"}, "system": {"environment", "version"}}.items():
        url = f"{API}/admin/{page}"
        assert fresh_client.get(url).status_code == 401
        assert fresh_client.get(url, headers=auth(ordinary)).status_code == 403
        response = fresh_client.get(url, headers=auth(token))
        assert response.status_code == 200
        assert keys <= response.json().keys()


def test_admin_task_filters_use_persisted_states(fresh_client, db):
    token, user_id, tenant_id = admin_token(fresh_client, db)
    completed = Task(tenant_id=tenant_id, user_id=user_id, task_type="compose_sync",
                     state="SUCCEEDED", progress=100)
    canceled = Task(tenant_id=tenant_id, user_id=user_id, task_type="revise", state="CANCELED")
    db.add_all([completed, canceled])
    db.commit()

    for task in (completed, canceled):
        response = fresh_client.get(f"{API}/admin/tasks", params={"state": task.state}, headers=auth(token))
        assert response.status_code == 200
        assert all(row["state"] == task.state for row in response.json()["tasks"])
        assert any(row["task_id"] == task.id and row["task_type"] == task.task_type
                   for row in response.json()["tasks"])


def test_admin_gpu_reports_missing_device_and_driver_failure(fresh_client, db, monkeypatch):
    from app.api.v1 import admin

    token, _, _ = admin_token(fresh_client, db)
    url = f"{API}/admin/gpu"
    monkeypatch.setattr(admin.shutil, "which", lambda _name: "nvidia-smi")
    for diagnostic, expected in (("No devices were found", "no_devices"),
                                 ("Failed to initialize NVML", "unavailable")):
        def failed_query(args, **kwargs):
            raise subprocess.CalledProcessError(6, args, stderr=diagnostic)

        monkeypatch.setattr(admin.subprocess, "run", failed_query)
        response = fresh_client.get(url, headers=auth(token))
        assert response.status_code == 200
        assert response.json() == {"status": expected, "devices": []}


def test_admin_rights_only_counts_explicit_boolean_consent(fresh_client, db):
    token, user_id, tenant_id = admin_token(fresh_client, db)
    url = f"{API}/admin/rights"
    before = fresh_client.get(url, headers=auth(token)).json()["voice_consents"]
    for scope in ({"analyze": True, "synthesize": "true", "train": "invalid"},
                  {"analyze": False, "synthesize": True, "train": 1}, {}):
        db.add(VoiceProfile(tenant_id=tenant_id, user_id=user_id, consent_scope=scope))
    db.commit()

    response = fresh_client.get(url, headers=auth(token))
    assert response.status_code == 200
    assert response.json()["voice_consents"] == {
        "analyze": before["analyze"] + 1, "synthesize": before["synthesize"] + 1, "train": before["train"],
    }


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
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(fresh_client.post, url, headers=auth(admin_t))
        second = pool.submit(fresh_client.post, url, headers=auth(admin_t))
        assert first.result().status_code == second.result().status_code == 200
    db.expire_all()
    assert db.query(QuotaAccount).filter(
        QuotaAccount.user_id == user["user"]["id"]).first().balance == 10000 + pro["quota_tokens"]
    orders = fresh_client.get(f"{API}/admin/members/orders", headers=auth(admin_t)).json()["orders"]
    order = next(item for item in orders if item["id"] == order_id)
    assert order["username"] == user["user"]["username"] and order["status"] == "paid"


def test_admin_adjusts_member_level(fresh_client, db):
    user = reg(fresh_client).json()
    admin_t, _, _ = admin_token(fresh_client, db)
    resp = fresh_client.post(
        f"{API}/admin/members/users/{user['user']['id']}/level",
        json={"level_code": "studio"}, headers=auth(admin_t))
    assert resp.status_code == 200, resp.text
    me = fresh_client.get(f"{API}/membership/me", headers=auth(user["token"])).json()
    assert me["subscription"]["level_code"] == "studio"
