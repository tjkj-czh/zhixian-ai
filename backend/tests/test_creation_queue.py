from concurrent.futures import ThreadPoolExecutor
import json
from uuid import uuid4

from sqlalchemy import text

from app.core.database import engine
from app.domain.models import MusicProject, Task
from app.services.creation_queue import _claim, run_once

ROOT = "/api/v1/creation-tasks"


def account(client):
    r = client.post("/api/v1/auth/register", json={"username": "queue_" + uuid4().hex,
                    "password": "Queues!2026-unit"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}


def submit(client, headers, name="《列车》", key=None):
    return client.post(ROOT + "/compose", headers={**headers, "Idempotency-Key": key or uuid4().hex},
                       json={"clues": name, "route": "local", "instrumental": True})


def test_submit_finish_and_isolation(client, db):
    owner, other = account(client), account(client)
    key = uuid4().hex
    reply = submit(client, owner, key=key)
    assert reply.status_code == 202 and reply.json()["state"] == "QUEUED"
    url = ROOT + "/" + reply.json()["task_id"]
    assert submit(client, owner, key=key).json()["task_id"] == reply.json()["task_id"]
    assert submit(client, owner, "不同内容", key).status_code == 409
    assert client.post(ROOT + "/compose", headers=owner, json={}).status_code == 422
    assert client.post(ROOT + "/compose", headers=owner, json={"clues": "缺键"}).status_code == 422
    for suffix in ("", "/cancel", "/retry"):
        method = "POST" if suffix else "GET"
        assert client.request(method, url + suffix, headers=other).status_code == 404
        assert client.request(method, url + suffix).status_code == 401
    assert client.get(ROOT, headers=other).json()["tasks"] == []
    assert run_once()
    result = client.get(url, headers=owner).json()
    assert result["state"] == "SUCCEEDED" and result["progress"] == 100
    assert [e.get("stage") for e in result["events"][1:]] == [
        "PREPARING", "GENERATING_LYRICS", "BUILDING_SCORE", "RENDERING_AUDIO", "SAVING_ASSETS", "COMPLETED"]
    assert db.get(MusicProject, result["project_id"]).head_version_id == result["result"]["version_id"]
    assert client.post(url + "/retry", headers=owner).status_code == 409


def test_cancel_retry_and_recover_after_worker_connection_dies(client, db):
    owner = account(client)
    job = submit(client, owner).json()
    url = ROOT + "/" + job["task_id"]
    assert client.post(url + "/cancel", headers=owner).json()["state"] == "CANCELED"
    assert not run_once()
    assert client.post(url + "/retry", headers=owner).json()["state"] == "QUEUED"
    with engine.connect() as abandoned:
        task_id, _, _ = _claim(abandoned)
        assert task_id == job["task_id"]
        abandoned.invalidate()
    assert client.get(url, headers=owner).json()["state"] == "RUNNING"
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: run_once(), range(2)))
    assert any(outcomes)
    result = client.get(url, headers=owner).json()
    assert result["state"] == "SUCCEEDED"
    assert [event.get("stage") for event in result["events"]].count("RECOVERED") == 1
    assert db.query(MusicProject).filter_by(id=result["project_id"]).count() == 1


def test_failed_render_retry_and_version_conflict(client, db, monkeypatch):
    from app.services import creation_queue
    owner = account(client)
    job = submit(client, owner).json()
    url = ROOT + "/" + job["task_id"]
    compose = creation_queue.compose
    def broken(*args, **kwargs):
        raise OSError("internal path")
    monkeypatch.setattr(creation_queue, "compose", broken)
    assert run_once()
    failure = client.get(url, headers=owner).json()
    assert failure["state"] == "FAILED" and "internal path" not in failure["error"]
    assert client.get("/api/v1/projects", headers=owner).json()["projects"] == []
    monkeypatch.setattr(creation_queue, "compose", compose)
    assert client.post(url + "/retry", headers=owner).status_code == 200
    assert run_once()
    result = client.get(url, headers=owner).json()
    rev = ROOT + "/projects/" + result["project_id"] + "/revise"
    assert client.post(rev, headers=owner, json={}).status_code == 422
    assert client.post(rev, headers=owner, json={"instruction": "修改"}).status_code == 422
    data = {"instruction": "关于回家的灯", "base_version_id": result["result"]["version_id"]}
    jobs = [client.post(rev, headers={**owner, "Idempotency-Key": uuid4().hex}, json=data).json() for _ in range(2)]
    assert run_once()
    assert run_once()
    states = [client.get(ROOT + "/" + job["task_id"], headers=owner).json()["state"] for job in jobs]
    assert states == ["SUCCEEDED", "FAILED"]
    assert len(client.get("/api/v1/projects/" + result["project_id"], headers=owner).json()["project"]["versions"]) == 2


def test_vocal_request_requires_engine_and_publishes_no_unrelated_midi(client, monkeypatch):
    from app.gateways import vocal_music
    from app.services import lyrics_service, score_render

    owner = account(client)
    headers = {**owner, "Idempotency-Key": uuid4().hex}
    data = {"clues": "创作《战鼓》史诗战歌", "route": "fast", "vocal": True}
    monkeypatch.setattr(vocal_music, "available", lambda: False)
    assert client.post(ROOT + "/compose", headers=headers, json=data).status_code == 503
    monkeypatch.setattr(vocal_music, "available", lambda: True)
    assert client.post(ROOT + "/compose", headers=headers,
                       json={**data, "use_latest_profile": True}).status_code == 422
    assert client.post(ROOT + "/compose", headers=headers, json={**data, "route": "local"}).status_code == 422
    sample = {"sections": [
        {"type": "主歌1", "lines": ["夜半擦亮长枪", "我听城头风响", "把一封信折好", "贴在旧日衣裳",
                                   "城外响起一声哨", "马蹄停在那道桥", "我赶下城去察看", "河水已经漫过腰"]},
        {"type": "副歌", "lines": ["把天光带回家", "踏过冰雪飞沙", "听见鼓声响起", "护住城门之下"]},
        {"type": "主歌2", "lines": ["昨夜桥面已塌", "弟兄下马牵缰", "齐肩趟过浅滩", "手扶断裂旗杆",
                                   "我把缰绳递给他", "他伸手拉我上岸", "回身又数了一遍", "弟兄全都在眼前"]},
        {"type": "桥段", "lines": ["若我不能回去", "请把那封信捎上"]},
        {"type": "最终副歌", "lines": ["把天光带回家", "看见屋顶升霞", "铁蹄收在城外", "孩子推门喊爸"]},
        {"type": "尾声", "lines": ["长枪倚在门旁", "那封信还温烫"]},
    ]}
    monkeypatch.setattr(lyrics_service.llm_gateway, "available", lambda: False)
    attempts = iter(("{}", json.dumps(sample, ensure_ascii=False), json.dumps(sample, ensure_ascii=False)))
    monkeypatch.setattr(lyrics_service.llm_gateway, "chat", lambda *args, **kwargs: next(attempts))

    def rendered(spec, plan, lyrics, *, progress):
        assert plan.style == "march" and any(section["lines"] for section in lyrics["sections"])
        params = vocal_music._song_input(spec, plan, lyrics)
        assert params["audio_duration"] > 60
        assert params["vocal_language"] == "zh"
        assert params["lyrics"].startswith("[Verse 1]") and "[Final Chorus]" in params["lyrics"]
        assert params["lyrics"].endswith("[Outro]\n长枪倚在门旁\n那封信还温烫")
        progress("CHECKING_VOCALS")
        import numpy as np
        wav = score_render._wav(np.full((240000, 2), .1, dtype=np.float32), 24000)
        return wav, vocal_music._audio_info(wav)

    monkeypatch.setattr(vocal_music, "render", rendered)
    reply = client.post(ROOT + "/compose", headers=headers, json=data)
    assert reply.status_code == 202
    assert run_once()
    task = client.get(ROOT + "/" + reply.json()["task_id"], headers=owner).json()
    assert task["state"] == "SUCCEEDED"
    assert [event.get("stage") for event in task["events"]][-4:] == [
        "RENDERING_VOCALS", "CHECKING_VOCALS", "SAVING_ASSETS", "COMPLETED"]
    project = client.get("/api/v1/projects/" + task["project_id"], headers=owner).json()["project"]
    assert project["synth"]["audio_kind"] == "vocal_mix" and project["midi_url"] is None
    assert client.get("/api/v1/projects/" + task["project_id"] + "/audio", headers=owner).status_code == 200


def test_online_lyrics_failure_never_publishes_template(client, monkeypatch):
    from app.services import lyrics_service

    owner = account(client)
    def unavailable(*args, **kwargs):
        raise RuntimeError("offline")
    monkeypatch.setattr(lyrics_service.llm_gateway, "chat", unavailable)
    response = client.post(ROOT + "/compose", headers={**owner, "Idempotency-Key": uuid4().hex},
                           json={"clues": "写一首叙事歌曲", "route": "fast"})
    assert response.status_code == 202
    assert run_once()
    job = client.get(ROOT + "/" + response.json()["task_id"], headers=owner).json()
    assert job["state"] == "FAILED" and "歌词模型" in job["error"]
    assert client.get("/api/v1/projects", headers=owner).json()["projects"] == []


def test_cover_uses_song_brief_and_isolated_asset(client, db, monkeypatch):
    from app.domain.models import LLMProviderConfig, MusicAsset, StorageCleanupTask
    from app.gateways.provider_connection import credential_cipher
    from app.services import project_covers

    owner, other = account(client), account(client)
    brief = "Narrative cover seed " + uuid4().hex
    provider = LLMProviderConfig(name="cover test", model="gpt-image-2.5", capability="image",
                                 base_url="https://supplier.example/v1", json_output=False, enabled=True,
                                 encrypted_key=credential_cipher().encrypt(b"test-key").decode())
    db.add(provider)
    db.commit()
    calls = []

    def render(base, key, model, prompt):
        assert model == provider.model and key == "test-key"
        assert brief in prompt, repr(prompt)
        calls.append(prompt)
        return b"test cover bytes"

    monkeypatch.setattr(project_covers, "generate_image", render)
    try:
        job = submit(client, owner, "story " + brief).json()
        assert run_once()
        result = client.get(ROOT + "/" + job["task_id"], headers=owner).json()
        project_id = result["project_id"]
        path = "/api/v1/projects/" + project_id
        assert client.get(path, headers=owner).json()["project"]["cover_state"] == "QUEUED"
        assert run_once() and len(calls) == 1
        assert client.get(path + "/cover", headers=other).status_code == 404
        cover = client.get(path + "/cover", headers=owner)
        assert cover.content == b"test cover bytes" and cover.headers["content-type"] == "image/webp"
        assert client.get(path + "/cover", headers=other).status_code == 404
        listing = client.get("/api/v1/projects", headers=owner).json()["projects"]
        assert len(listing) == 1 and listing[0]["has_cover"]
        status = client.get(path + "/cover/status", headers=owner).json()
        assert status["has_cover"] and status["cover_state"] == "SUCCEEDED"
        asset = db.query(MusicAsset).filter_by(project_id=project_id, kind="cover").one()
        key = asset.storage_key
        assert client.delete(path, headers=owner).status_code == 200
        assert db.query(StorageCleanupTask).filter_by(storage_key=key, reason="delete_project").count() == 1
    finally:
        db.delete(provider)
        db.commit()


def test_ace_step_float_wav_is_converted_to_playable_pcm():
    import struct

    from app.gateways import vocal_music

    samples = struct.pack("<ff", .25, -.25) * 480000
    chunks = (struct.pack("<4sIHHIIHH", b"fmt ", 16, 3, 2, 48000, 384000, 8, 32)
              + struct.pack("<4sI", b"data", len(samples)) + samples)
    wav = vocal_music._to_pcm16(struct.pack("<4sI4s", b"RIFF", len(chunks) + 4, b"WAVE") + chunks)
    metadata = vocal_music._audio_info(wav)
    assert (metadata["duration"], metadata["channels"], metadata["sample_rate"]) == (10, 2, 48000)
