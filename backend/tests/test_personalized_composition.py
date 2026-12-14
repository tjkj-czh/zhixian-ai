from io import BytesIO
import uuid
import wave

from app.domain.models import StorageCleanupTask, VoiceProfile
from app.services import arrangement, lyrics_service

API = "/api/v1"


def _user(client):
    reply = client.post(f"{API}/auth/register", json={
        "username": "composer_" + uuid.uuid4().hex[:14], "password": "Composition-2026-test",
    })
    assert reply.status_code == 200, reply.text
    data = reply.json()
    return data["user"], {"Authorization": f"Bearer {data['token']}"}


def _generate(client, headers, **extra):
    response = client.post(f"{API}/projects/compose", headers=headers, json={
        "clues": "写一首《海风的来信》，F大调，112 BPM，原声民谣，温柔",
        "instrumental": True, "route": "local", **extra,
    })
    assert response.status_code == 200, response.text
    return response.json()


def _test_song_lyrics(topic, clues, style, bpm, voice_info=None, key="C", *, local=False):
    sections = [
        {"type": name, "lines": [f"{name}测试歌词第一句", f"{name}测试歌词第二句"]}
        for name in ("主歌1", "副歌", "主歌2", "桥段", "最终副歌", "尾声")
    ]
    return {"title": "测试歌曲", "sections": sections}, "llm"


def test_personalized_prompt_creates_replayable_score_and_private_assets(client, db):
    user, headers = _user(client)
    _, stranger = _user(client)
    low = VoiceProfile(user_id=user["id"], tenant_id=user["tenant_id"], name="低声线",
                       measurement_source="uploaded_audio", min_midi=44.1, max_midi=59.8,
                       comfort_min_midi=49, comfort_max_midi=55, features={"brightness": .24})
    high = VoiceProfile(user_id=user["id"], tenant_id=user["tenant_id"], name="高声线",
                        measurement_source="uploaded_audio", min_midi=63.3, max_midi=78.9,
                        comfort_min_midi=68, comfort_max_midi=74, features={"brightness": .78})
    db.add_all([low, high])
    db.commit()
    stranger_post = client.post(f"{API}/projects/compose", headers=stranger,
                               json={"clues": "民谣", "voice_profile_id": low.id, "instrumental": True})
    assert stranger_post.status_code == 404

    first = _generate(client, headers, voice_profile_id=low.id)
    second = _generate(client, headers, voice_profile_id=high.id)
    for item, profile, hard_range in ((first, low, [45, 59]), (second, high, [64, 78])):
        assert item["title"] == "海风的来信"
        assert (item["spec"]["key"], item["spec"]["mode"], item["spec"]["tempo"]) == ("F", "major", 112)
        assert item["spec"]["meter"] == "6/8"
        fit = item["arrangement"]["voice_fit"]
        assert fit["profile_id"] == profile.id
        assert fit["brightness"] == profile.features["brightness"]
        assert fit["range_midi"] == hard_range
        tracks = item["score"]["tracks"]
        assert [t["name"] for t in tracks] == ["主旋律", "和声", "吉他", "贝斯", "鼓组"]
        assert all(t["notes"] for t in tracks)
        assert all(hard_range[0] <= note["pitch"] <= hard_range[1] for note in tracks[0]["notes"])
        verse = [note["pitch"] for note in tracks[0]["notes"] if 2 * 1440 <= note["start_tick"] < 6 * 1440]
        assert verse and all(profile.comfort_min_midi <= note <= profile.comfort_max_midi for note in verse)
        audio = client.get(f"{API}/projects/{item['id']}/audio", headers=headers)
        assert audio.status_code == 200 and audio.content.startswith(b"RIFF")
        with wave.open(BytesIO(audio.content)) as file:
            assert file.getnchannels() == 2
            assert file.getnframes() > file.getframerate() * 20
            assert any(file.readframes(file.getframerate() * 2))
        midi = client.get(item["midi_url"], headers=headers)
        assert midi.status_code == 200 and midi.content[:14] == b"MThd\x00\x00\x00\x06\x00\x01\x00\x06\x01\xe0"
        assert client.get(item["midi_url"], headers=stranger).status_code == 404
        assert client.get(f"{API}/projects/{item['id']}/audio", headers=stranger).status_code == 404

    assert first["score"]["tracks"][1]["notes"][0]["pitch"] > second["score"]["tracks"][1]["notes"][0]["pitch"]
    by_id = {p["id"]: p for p in client.get(f"{API}/projects", headers=headers).json()["projects"]}
    assert by_id[first["id"]]["has_midi"] and by_id[second["id"]]["has_midi"]
    assert client.get(f"{API}/projects/{first['id']}", headers=headers).json()["project"]["score"] == first["score"]
    deletion = client.delete(f"{API}/projects/{first['id']}", headers=headers)
    assert deletion.status_code == 200, deletion.text
    assert client.get(first["midi_url"], headers=headers).status_code == 404
    assert db.query(StorageCleanupTask).filter_by(user_id=user["id"], reason="delete_project").count() == 2


def test_prompt_controls_style_and_rendering_without_a_profile(client):
    _, headers = _user(client)
    a = _generate(client, headers, use_latest_profile=True)
    b = _generate(client, headers, clues="电子舞曲，速度124BPM，欢快，萨克斯主奏，轻鼓", use_latest_profile=True)
    assert a["arrangement"]["voice_fit"]["profile_id"] is None
    assert b["arrangement"]["style"] == "电子舞曲"
    assert b["spec"]["tempo"] == 124
    assert b["score"]["tracks"][0]["instrument"] == "sax"
    assert b["score"]["tracks"][3]["instrument"] == "synth_bass"
    assert b["arrangement"]["plan"]["energy"] == "soft"
    invalid = client.post(f"{API}/projects/compose", headers=headers,
                          json={"instrumental": True, "clues": " "})
    assert invalid.status_code == 422


def test_nonlocal_instrumental_requires_formal_music_engine(client, monkeypatch):
    _, headers = _user(client)
    monkeypatch.setattr("app.api.v1.projects.vocal_music.engine_available", lambda: False)
    response = client.post(f"{API}/projects/compose", headers=headers,
                           json={"clues": "为雨夜创作器乐", "instrumental": True, "route": "fast"})
    assert response.status_code == 503
    assert "未生成替代样带" in response.json()["detail"]


def test_gateway_plan_is_validated_and_used(client, monkeypatch):
    _, headers = _user(client)
    monkeypatch.setattr(lyrics_service, "generate", _test_song_lyrics)
    gateway = arrangement.llm_gateway
    monkeypatch.setattr(gateway, "available", lambda: True)
    monkeypatch.setattr(gateway, "chat", lambda *_args, **_kwargs: '''
      {"title":"晨光","style":"soul","mood":"uplifting","verse":[1,6,2,5],"chorus":[4,5,3,1],
       "motif":[0,1,0,2],"chorus_phrases":[[0,2,3,1],[0,-1,2,0],[0,3,2,1],[0,1,0,-1]],
       "lead":"sax","energy":"strong"}
    ''')
    generated = _generate(client, headers, route="fast", instrumental=False,
                           clues="写一首登山时能哼唱的曲子")
    assert generated["engine"] == "llm"
    assert generated["arrangement"]["plan"]["chorus_phrases"][0] == [0, 2, 3, 1]
    assert generated["score"]["tracks"][0]["instrument"] == "sax"

    monkeypatch.setattr(gateway, "chat", lambda *_args, **_kwargs: '{"style":"unknown"}')
    fallback = _generate(client, headers, route="fast", instrumental=False)
    assert fallback["arrangement"]["plan"]["style"] in arrangement.STYLE_MAP


def test_war_song_brief_cannot_fall_back_to_pop(client, monkeypatch):
    _, headers = _user(client)
    monkeypatch.setattr(lyrics_service, "generate", _test_song_lyrics)
    gateway = arrangement.llm_gateway
    monkeypatch.setattr(gateway, "available", lambda: True)
    monkeypatch.setattr(gateway, "chat", lambda *args, **kwargs:
                        '{"title":"万军破晓","style":"pop","mood":"gentle","verse":[1,1,6,5],'
                        '"chorus":[1,6,3,7],"motif":[0,0,2,4],"energy":"soft","lead":"piano"}')
    for route in ("local",):
        item = _generate(client, headers, topic="战争", style="自动匹配", route=route,
                         instrumental=False,
                         clues="慷慨激荡的战歌，大气蓬勃，数以万计的军队场面，冲锋陷阵的豪迈，鼓舞人心")
        assert item["spec"]["genre"] == "史诗战歌" and item["spec"]["tempo"] == 116
        assert item["arrangement"]["plan"]["energy"] == "strong"
        assert [track["instrument"] for track in item["score"]["tracks"]] == [
            "horn", "strings", "trumpet", "tuba", "drums"]
        assert client.get(item["midi_url"], headers=headers).content.startswith(b"MThd")

