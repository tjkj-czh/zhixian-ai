from collections import Counter
from uuid import uuid4

from app.domain.models import MusicAsset, MusicProject
from app.gateways import storage

ROOT = "/api/v1/projects"


def auth(client):
    response = client.post("/api/v1/auth/register",
                           json={"username": "works_" + uuid4().hex, "password": "Works-2026-local-test"})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_lyrics_versions_and_idempotency(client, db):
    headers = {**auth(client), "Idempotency-Key": uuid4().hex}
    stranger = auth(client)
    prompt = {"clues": "《远山的信》", "style": "民谣", "route": "local"}
    created = client.post(ROOT + "/compose", headers=headers, json=prompt)
    assert created.status_code == 200, created.text
    first = created.json()
    assert first["lyrics"]["sections"] and len(first["score"]["tracks"]) == 5
    root = ROOT + "/" + first["id"]
    replay = client.post(ROOT + "/compose", headers=headers, json=prompt)
    assert replay.status_code == 200 and replay.json()["id"] == first["id"]
    assert client.post(ROOT + "/compose", headers=headers, json={**prompt, "clues": "另一首歌"}).status_code == 409
    assert client.get(root, headers=stranger).status_code == 404
    assert client.get(root + "/audio", headers=stranger).status_code == 404
    assert client.get(root + "/audio").status_code == 401
    old_audio = client.get(root + "/audio", headers=headers).content
    data = {"sections": [{"type": "主歌", "lines": ["走过长街", "看见故乡的灯"]}],
            "base_version_id": first["head_version_id"]}
    edited = client.post(root + "/revise", headers=headers, json=data)
    assert edited.status_code == 200, edited.text
    assert edited.json()["version_no"] == 2
    assert edited.json()["lyrics"]["sections"] == data["sections"]
    assert client.post(root + "/revise", headers=headers, json=data).status_code == 409
    assert client.post(root + "/revise", headers=headers, json={}).status_code == 422
    assert client.post(root + "/revise", headers=stranger, json=data).status_code == 404
    assert client.get(root + "/audio", headers=headers, params={"version_id": first["head_version_id"]}).content == old_audio
    switch = root + "/versions/" + first["head_version_id"] + "/activate"
    assert client.post(switch, headers=stranger).status_code == 404
    assert client.post(switch, headers=headers).status_code == 200
    assert client.get(root + "/audio", headers=headers).content == old_audio
    detail = client.get(root, headers=headers).json()["project"]
    assert detail["version_no"] == 1
    assert [v["is_current"] for v in detail["versions"]] == [True, False]
    assert all(v["instruments"] for v in detail["versions"])
    assert detail["instruments"] == detail["versions"][0]["instruments"]
    assert "吉他（钢弦吉他）" in detail["instruments"]
    assets = db.query(MusicAsset).filter_by(project_id=first["id"]).all()
    assert Counter(asset.kind for asset in assets) == {"audio": 2, "midi": 2}
    assert all(storage.path(asset.storage_key).stat().st_size == asset.size_bytes for asset in assets)


def test_failed_publish_cleans_written_asset_and_can_retry(client, db, monkeypatch):
    headers = {**auth(client), "Idempotency-Key": uuid4().hex}
    before = set(storage.root.glob("audio/*"))
    save = storage.write
    def write(key, data):
        if key.endswith(".mid"):
            raise OSError("simulated disk error")
        return save(key, data)
    monkeypatch.setattr(storage, "write", write)
    prompt = {"clues": "失败可重试", "instrumental": True, "route": "local"}
    failure = client.post(ROOT + "/compose", headers=headers, json=prompt)
    assert failure.status_code == 500
    assert client.get(ROOT, headers=headers).json()["projects"] == []
    assert set(storage.root.glob("audio/*")) == before
    monkeypatch.setattr(storage, "write", save)
    retry = client.post(ROOT + "/compose", headers=headers, json=prompt)
    assert retry.status_code == 200, retry.text
    assert db.get(MusicProject, retry.json()["id"])


def test_arrangement_revision_applies_style_and_tempo_but_manual_lyrics_keep_score(client):
    headers = auth(client)
    first = client.post(ROOT + "/compose", headers=headers, json={
        "clues": "《远山的信》", "style": "民谣", "route": "local"}).json()
    root = ROOT + "/" + first["id"]
    revised = client.post(root + "/revise", headers=headers, json={
        "instruction": "改成史诗战歌，116 BPM，D小调，铜管和战鼓逐段增强",
        "base_version_id": first["head_version_id"]})
    assert revised.status_code == 200, revised.text
    song = revised.json()
    assert (song["spec"]["genre"], song["spec"]["tempo"], song["spec"]["key"], song["spec"]["mode"]) == (
        "史诗战歌", 116, "D", "minor")
    assert song["score"] != first["score"]
    assert [track["instrument"] for track in song["score"]["tracks"]] == [
        "horn", "strings", "trumpet", "tuba", "drums"]
    edited = client.post(root + "/revise", headers=headers, json={
        "sections": [{"type": "主歌", "lines": ["风吹过城门", "我拾起旧旗"]}],
        "base_version_id": song["head_version_id"]}).json()
    def pitches(score):
        return [[(note["pitch"], note["start_tick"], note["duration_tick"]) for note in track["notes"]]
                for track in score["tracks"]]
    assert pitches(edited["score"]) == pitches(song["score"])


def test_vocal_version_instruments_use_each_saved_arrangement():
    from app.api.v1.projects import _version_instruments
    from app.domain.models import MusicVersion

    first = MusicVersion(manifest={"score": None, "arrangement": {"plan": {
        "lead": "nylon", "vocal_caption": "Warm nylon guitar, soft brushed percussion, sparse piano and subtle strings",
    }}})
    second = MusicVersion(manifest={"score": None, "arrangement": {"plan": {
        "lead": "steel", "vocal_caption": "Fingerpicked steel-string guitar, soft nylon guitar and light brush percussion",
    }}})
    assert _version_instruments(first) == ["尼龙吉他", "钢琴", "弦乐", "刷子鼓"]
    assert _version_instruments(second) == ["钢弦吉他", "尼龙吉他", "刷子鼓"]
