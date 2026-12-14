from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

from app.domain.models import MusicProject
from app.services import creative_assistant

ROOT = "/api/v1/assistant/sessions"


@pytest.fixture(autouse=True)
def offline_gateway(monkeypatch):
    monkeypatch.setattr(creative_assistant.llm_gateway, "available", lambda: False)


@pytest.fixture
def login(client):
    def register():
        reply = client.post("/api/v1/auth/register", json={
            "username": f"ziqi_{uuid4().hex[:20]}", "password": "ZiqiTest-2026-m",
        })
        assert reply.status_code == 200, reply.text
        auth = reply.json()
        return {"Authorization": f"Bearer {auth['token']}"}, auth["user"]
    return register


def _create(client, headers, **fields):
    response = client.post(ROOT, headers=headers, json=fields)
    assert response.status_code == 200, response.text
    return response.json()["session"]


def _chat(client, headers, session_id, message, request_id):
    return client.post(f"{ROOT}/{session_id}/chat", headers=headers,
                       json={"message": message, "request_id": request_id})


def test_conversation_persists_engine_and_revised_brief(client, login):
    headers, _ = login()
    new = _create(client, headers)
    assert new["title"] == "新对话"
    assert new["messages"] == [] and new["engine"] is None and new["brief"] is None
    first_message = "想写一首温暖怀旧的民谣，讲回老家看见村口老槐树"
    sent = _chat(client, headers, new["id"], first_message, "first").json()
    assert sent["engine"] == "template"
    assert sent["brief"] == {"topic": "思乡", "mood": "温暖 · 怀念", "style": "原声民谣", "clues": first_message}
    changed = _chat(client, headers, new["id"], "保留老槐树，改成巴萨诺瓦，情绪宁静治愈", "second").json()
    assert changed["brief"]["style"] == "巴萨诺瓦"
    assert changed["brief"]["mood"] == "宁静 · 治愈"
    assert changed["brief"]["topic"] == "思乡"
    assert first_message in changed["brief"]["clues"]
    assert [turn["role"] for turn in changed["messages"]] == ["user", "assistant"] * 2
    assert client.get(ROOT + "/" + new["id"], headers=headers).json()["session"] == changed["session"]
    another = _create(client, headers, title="另一首歌")
    listing = client.get(ROOT, headers=headers).json()["sessions"]
    assert [entry["id"] for entry in listing] == [another["id"], new["id"]]
    assert "messages" not in listing[0]
    assert client.delete(ROOT + "/" + another["id"], headers=headers).json()["deleted"] == another["id"]
    assert client.get(ROOT + "/" + another["id"], headers=headers).status_code == 404


@pytest.mark.parametrize("method,suffix,body", [
    ("GET", "", None), ("POST", "", {}), ("GET", "/missing", None),
    ("POST", "/missing/chat", {"message": "民谣"}), ("DELETE", "/missing", None),
])
def test_all_routes_require_login(client, method, suffix, body):
    response = client.request(method, ROOT + suffix, json=body)
    assert response.status_code == 401


def test_sessions_and_project_link_are_private(client, login, db):
    own, user = login()
    other, another_user = login()
    project = MusicProject(tenant_id=user["tenant_id"], user_id=user["id"], title="私有项目")
    db.add(project)
    db.commit()
    linked = _create(client, own, project_id=project.id)
    assert client.get(ROOT, headers=other).json()["sessions"] == []
    for endpoint, method in (("", "GET"), ("", "DELETE"), ("/chat", "POST")):
        response = client.request(method, f"{ROOT}/{linked['id']}{endpoint}", headers=other,
                                  json={"message": "测试"})
        assert response.status_code == 404
    assert client.post(ROOT, headers=other, json={"project_id": project.id}).status_code == 404
    assert client.post(ROOT, headers=own, json={"project_id": "missing"}).status_code == 404
    assert user["id"] != another_user["id"]


@pytest.mark.parametrize("payload,code", [
    ({}, 400), ({"message": "  \n"}, 400), ({"message": "长" * 2001}, 400),
    ({"message": []}, 422), ({"message": "民谣", "request_id": ".."}, 422),
])
def test_invalid_messages_are_rejected_without_history(client, login, payload, code):
    headers, _ = login()
    session = _create(client, headers)
    response = client.post(f"{ROOT}/{session['id']}/chat", headers=headers, json=payload)
    assert response.status_code == code
    assert client.get(f"{ROOT}/{session['id']}", headers=headers).json()["session"]["messages"] == []


def test_create_validation(client, login):
    headers, _ = login()
    assert client.post(ROOT, headers=headers).status_code == 422
    assert client.post(ROOT, headers=headers, json={"title": []}).status_code == 422
    assert _create(client, headers, title=" ")["title"] == "新对话"


def test_retry_after_commit_does_not_append_another_turn(client, login):
    headers, _ = login()
    session = _create(client, headers)
    session_id = session["id"]
    first = _chat(client, headers, session_id, "写一首民谣", "submission")
    assert first.status_code == 200
    assert _chat(client, headers, session_id, "写一首民谣", "submission").json() == first.json()
    conflict = _chat(client, headers, session_id, "写一首摇滚", "submission")
    assert conflict.status_code == 409
    assert len(client.get(f"{ROOT}/{session_id}", headers=headers).json()["session"]["messages"]) == 2


def test_concurrent_posts_are_serialized(client, login, monkeypatch):
    headers, _ = login()
    session = _create(client, headers)
    waiting, release = Event(), Event()
    respond = creative_assistant.respond

    def blocked(*args):
        waiting.set()
        assert release.wait(6)
        return respond(*args)
    monkeypatch.setattr(creative_assistant, "respond", blocked)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(_chat, client, headers, session["id"], "写一首民谣", "same")
        try:
            assert waiting.wait(5)
            duplicate = _chat(client, headers, session["id"], "写一首民谣", "same")
            assert duplicate.status_code == 409
        finally:
            release.set()
        assert first.result(timeout=6).status_code == 200
    assert len(_chat(client, headers, session["id"], "写一首民谣", "same").json()["messages"]) == 2


def test_gateway_and_invalid_output(client, login, monkeypatch):
    headers, _ = login()
    session = _create(client, headers)
    gateway = creative_assistant.llm_gateway
    monkeypatch.setattr(gateway, "available", lambda: True)
    history = []
    def call(messages, **kwargs):
        history.extend(messages)
        assert kwargs["retries"] == 0
        return ('{"reply":"用木吉他分解和弦铺开月色，副歌让笛声回应。",'
                '"brief":{"topic":"思乡","mood":"克制","style":"原声民谣","clues":"月下看向家乡的方向"}}')
    monkeypatch.setattr(gateway, "chat", call)
    sent = _chat(client, headers, session["id"], "我想写一首思乡歌", "llm").json()
    assert sent["engine"] == "llm"
    assert sent["brief"]["clues"] == "月下看向家乡的方向"
    assert history[-1] == {"role": "user", "content": "我想写一首思乡歌"}

    def unavailable(messages, **kwargs):
        assert "月下看向家乡的方向" in messages[0]["content"]
        assert messages[-2]["content"] == sent["reply"]
        raise RuntimeError("provider timeout containing secret")
    monkeypatch.setattr(gateway, "chat", unavailable)
    reply = _chat(client, headers, session["id"], "加入钢琴", "fallback")
    assert reply.status_code == 200
    assert reply.json()["engine"] == "template"
    assert "secret" not in reply.text
    assert "月下看向家乡的方向" in reply.json()["brief"]["clues"]
    monkeypatch.setattr(gateway, "chat", lambda *_args, **_kwargs: '{"reply":"回复"}')
    assert _chat(client, headers, session["id"], "保留钢琴", "bad").json()["engine"] == "template"

