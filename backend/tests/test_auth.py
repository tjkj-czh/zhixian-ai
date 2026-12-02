"""阶段二验收：注册、登录、会话、权限与数据隔离。"""
import uuid

from app.domain.models import MusicProject

API = "/api/v1"


def _register(client, password="secret123", name=None):
    name = name or ("u" + uuid.uuid4().hex[:10])
    resp = client.post(f"{API}/auth/register", json={"username": name, "password": password})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return name, data["token"], data["user"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_success(client):
    name, token, user = _register(client)
    assert token
    assert user["username"] == name
    assert user["role"] == "user"
    assert user["tenant_id"]


def test_register_duplicate_username(client):
    name, _, _ = _register(client)
    resp = client.post(f"{API}/auth/register", json={"username": name, "password": "secret123"})
    assert resp.status_code == 409
    assert "已存在" in resp.json()["detail"]


def test_register_rejects_short_password(client):
    resp = client.post(f"{API}/auth/register", json={"username": "shortpw" + uuid.uuid4().hex[:6], "password": "123"})
    assert resp.status_code == 422


def test_register_rejects_short_username(client):
    resp = client.post(f"{API}/auth/register", json={"username": "a", "password": "secret123"})
    assert resp.status_code == 422


def test_login_success(client):
    name, _, _ = _register(client)
    resp = client.post(f"{API}/auth/login", json={"username": name, "password": "secret123"})
    assert resp.status_code == 200
    assert resp.json()["token"]


def test_login_wrong_password(client):
    name, _, _ = _register(client)
    resp = client.post(f"{API}/auth/login", json={"username": name, "password": "wrongpass"})
    assert resp.status_code == 401


def test_login_unknown_user(client):
    resp = client.post(f"{API}/auth/login", json={"username": "nobody-" + uuid.uuid4().hex[:8], "password": "secret123"})
    assert resp.status_code == 401


def test_me_requires_token(client):
    assert client.get(f"{API}/auth/me").status_code == 401


def test_me_rejects_bad_token(client):
    assert client.get(f"{API}/auth/me", headers=_auth("not-a-real-token")).status_code == 401


def test_me_returns_current_user(client):
    name, token, user = _register(client)
    resp = client.get(f"{API}/auth/me", headers=_auth(token))
    assert resp.status_code == 200
    body = resp.json()["user"]
    assert body["id"] == user["id"]
    assert body["username"] == name


def test_admin_api_forbidden_for_normal_user(client):
    _, token, _ = _register(client)
    resp = client.get(f"{API}/admin/overview", headers=_auth(token))
    assert resp.status_code == 403


def test_admin_api_requires_login(client):
    assert client.get(f"{API}/admin/overview").status_code == 401


def test_projects_isolated_between_users(client, db):
    _, token_a, user_a = _register(client)
    _, _, user_b = _register(client)

    db.add(MusicProject(tenant_id=user_b["tenant_id"], user_id=user_b["id"], title="B的私密作品"))
    db.commit()

    resp = client.get(f"{API}/projects", headers=_auth(token_a))
    assert resp.status_code == 200
    titles = [p["title"] for p in resp.json()["projects"]]
    assert "B的私密作品" not in titles
    assert all(p.get("user_id", user_a["id"]) == user_a["id"] for p in resp.json()["projects"])


def test_project_detail_denied_for_other_user(client, db):
    _, _, user_b = _register(client)
    project = MusicProject(tenant_id=user_b["tenant_id"], user_id=user_b["id"], title="B的作品")
    db.add(project)
    db.commit()
    project_id = project.id

    _, token_a, _ = _register(client)
    resp = client.get(f"{API}/projects/{project_id}", headers=_auth(token_a))
    assert resp.status_code == 404
