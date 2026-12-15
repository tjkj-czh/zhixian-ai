"""Focused tests for the V1.1 music-engine request and measurement changes."""

import io
import struct
from types import SimpleNamespace
from unittest.mock import MagicMock
import wave

import numpy as np
import pytest

from app.gateways import vocal_music, vocal_qc
from app.services import lyrics_service
from scripts.analyze_music_audio import _parse_loudness, measure_samples


def _spec(*, meter="4/4", tempo=120):
    return SimpleNamespace(tempo=tempo, meter=meter, key="C", mode="major")


def _plan(style="pop"):
    return SimpleNamespace(style=style, mood="gentle", energy="medium", lead="piano",
                           vocal_caption="Keep the phrasing natural.")


def test_prompt_compiler_changes_music_direction_by_style():
    spec = _spec()
    prompts = {
        style: vocal_music.compile_music_prompt(spec, _plan(style), "zh", ["Verse 1", "Chorus"])
        for style in ("folk", "soul", "rock", "dance", "cinematic", "lofi")
    }

    assert len(set(prompts.values())) == 6
    assert "flexible phrase endings" in prompts["folk"]
    assert "tasteful runs" in prompts["soul"]
    assert "live-sounding drums" in prompts["rock"]
    assert "steady pulse" in prompts["dance"]
    assert "evolving strings" in prompts["cinematic"]
    assert "dusty drums" in prompts["lofi"]
    assert "minimal melisma" not in " ".join(prompts.values())


def test_vocal_input_builds_structure_without_fixed_vocal_restrictions():
    lyrics = {"sections": [
        {"type": "主歌1", "lines": ["风吹过", "夜色深"]},
        {"type": "副歌", "lines": ["我还在这里", "等到天明"]},
    ]}

    params = vocal_music._song_input(_spec(meter="6/8", tempo=96), _plan("soul"), lyrics)

    assert params["lyrics"] == "[Verse 1]\n风吹过\n夜色深\n\n[Chorus]\n我还在这里\n等到天明"
    assert "Verse 1 -> Chorus" in params["prompt"]
    assert "R&B and neo-soul" in params["prompt"]
    assert "minimal melisma" not in params["prompt"]
    assert params["time_signature"] == "6"
    assert params["audio_duration"] > 0
    assert "lm_model_path" not in params
    assert "batch_size" not in params


def test_vocal_prompt_uses_range_as_soft_guidance_without_claiming_pitch_control():
    from app.services.arrangement import VocalProfilePlan

    plan = _plan("soul")
    plan.voice_profile = VocalProfilePlan(
        profile_version="2.0", measurement_source="uploaded_audio",
        range_midi=(48, 72), comfort_midi=(53, 65),
        range_basis="measured", comfort_basis="measured",
    )

    prompt = vocal_music.compile_music_prompt(_spec(), plan, "zh", ["Verse 1", "Chorus"])

    assert "measured profile around C3–C5" in prompt
    assert "comfort area F3–F4" in prompt
    assert "does not provide precise pitch control" in prompt
    assert "Use the model's natural singer voice" in prompt


def test_instrumental_request_uses_supported_marker_and_preserves_brief():
    brief = "一段雨夜城市里逐渐释然的钢琴与弦乐纯音乐"

    params = vocal_music._instrumental_input(_spec(meter="6/8", tempo=120), _plan("cinematic"), brief)

    assert params["lyrics"] == "[Instrumental]"
    assert "rainy city" not in params["prompt"]
    assert brief in params["prompt"]
    assert params["time_signature"] == "6"
    assert params["audio_duration"] == vocal_music._instrumental_duration(_spec(meter="6/8", tempo=120))
    assert "instrumental" not in params
    assert "lm_model_path" not in params
    assert "batch_size" not in params


def test_duration_estimate_uses_consistent_compound_meter_pulse():
    spec = _spec(meter="6/8", tempo=120)

    assert vocal_music._beats_per_bar(spec.meter) == 2
    assert vocal_music._instrumental_duration(spec) == 40


def test_vocal_qc_tolerates_small_asr_errors_in_singing():
    lyrics = {"sections": [
        {"type": "主歌1", "lines": ["我把行李靠在木门边", "走到村口那棵老树前"]},
    ]}

    result = vocal_qc.check(lyrics, "我把心里靠在木门边，走到村口那棵老树前")

    assert result["match"] >= vocal_qc.MIN_LYRIC_MATCH
    assert result["passed"] is True
    assert result["failed_line"] is None


def test_vocal_qc_still_rejects_low_match_or_wrong_order():
    lyrics = {"sections": [
        {"type": "主歌1", "lines": ["春风吹过安静的街道", "我在灯火尽头等你"]},
        {"type": "副歌", "lines": ["沿着星光慢慢回家", "把这份想念唱给你听"]},
    ]}

    unrelated = vocal_qc.check(lyrics, "完全不同的歌词内容，没有相同的句子")
    reversed_order = vocal_qc.check(
        lyrics, "把这份想念唱给你听，沿着星光慢慢回家，我在灯火尽头等你，春风吹过安静的街道"
    )

    assert unrelated["passed"] is False
    assert unrelated["match"] < vocal_qc.MIN_LYRIC_MATCH
    assert reversed_order["passed"] is False
    assert reversed_order["match"] < vocal_qc.MIN_LYRIC_MATCH


def test_vocal_qc_reports_section_alignment_and_rejects_missing_core_hook():
    from app.services.lyrics_service import _vocal_sections

    lyrics = {"sections": _vocal_sections({"sections": [
        {"type": "主歌1", "lines": ["清早推开那扇门", "街角有人收摊", "把零钱放进衣袋", "沿着河岸慢慢走",
                                   "看见旧船靠了岸", "听见远处钟声响"]},
        {"type": "副歌", "lines": ["我把天光带回家", "再把故事说给你", "沿着熟悉的小路", "走到灯火亮起"]},
        {"type": "尾声", "lines": ["门前留着一盏灯", "明天仍有人等"]},
    ]})}
    expected_without_hook = "清早推开那扇门，街角有人收摊，把零钱放进衣袋，沿着河岸慢慢走，看见旧船靠了岸，听见远处钟声响，" \
                           "再把故事说给你，沿着熟悉的小路，走到灯火亮起，门前留着一盏灯，明天仍有人等"

    result = vocal_qc.check(lyrics, expected_without_hook)

    assert result["match"] >= vocal_qc.MIN_LYRIC_MATCH
    assert result["passed"] is False
    assert result["failed_line"] == "副歌核心句"
    assert [section["section"] for section in result["sections"]] == ["主歌1", "副歌", "尾声"]
    assert result["critical_lines"][0]["passed"] is False

    misplaced = vocal_qc.check(lyrics, expected_without_hook.replace("清早推开那扇门", "我把天光带回家"))

    assert misplaced["match"] >= vocal_qc.MIN_LYRIC_MATCH
    assert misplaced["passed"] is False
    assert misplaced["failed_line"] == "副歌核心句"


def test_vocal_lyrics_accept_dynamic_section_plan_and_reject_mismatch():
    from app.services.lyrics_service import _vocal_sections

    plan = [
        {"type": "主歌1", "line_count": 4},
        {"type": "副歌", "line_count": 4},
        {"type": "尾声", "line_count": 2},
    ]
    draft = {"sections": [
        {"type": "Verse 1", "lines": ["清晨走过石桥", "听见水声轻响", "把旧信收进口袋", "看着渡船离岸"]},
        {"type": "Chorus", "lines": ["我把故事唱给你", "让路灯陪我回家", "沿着熟悉小路", "等到窗前亮起"]},
        {"type": "Outro", "lines": ["门前留着一盏灯", "明天仍有人等"]},
    ]}

    result = _vocal_sections(draft, plan)

    assert [section["type"] for section in result] == ["主歌1", "副歌", "尾声"]
    assert sum(len(section["lines"]) for section in result) == 10
    with pytest.raises(ValueError, match="制作方案"):
        _vocal_sections(draft, [*plan[:-1], {"type": "尾声", "line_count": 3}])


def test_revision_plan_structure_tracks_the_final_lyrics():
    from app.services import composition
    from app.services.arrangement import PlannedLyricSection

    lyrics = {"sections": [
        {"type": "主歌1", "lines": ["清晨走过石桥", "听见水声轻响", "把旧信收进口袋", "看着渡船离岸"]},
        {"type": "副歌", "lines": ["我把故事唱给你", "让路灯陪我回家", "沿着熟悉小路", "等到窗前亮起"]},
        {"type": "尾声", "lines": ["门前留着一盏灯", "明天仍有人等"]},
    ]}
    plan = _plan()
    plan.lyric_structure = [PlannedLyricSection(type="主歌1", line_count=6),
                            PlannedLyricSection(type="副歌", line_count=4),
                            PlannedLyricSection(type="尾声", line_count=2)]

    composition._sync_plan_lyric_structure(plan, lyrics)

    assert [section.model_dump() for section in plan.lyric_structure] == [
        {"type": "主歌1", "line_count": 4},
        {"type": "副歌", "line_count": 4},
        {"type": "尾声", "line_count": 2},
    ]


def test_revision_only_treats_explicit_structure_requests_as_restructure():
    from app.services.composition import _requests_lyric_restructure

    assert _requests_lyric_restructure("请调整段落顺序，把桥段放到第二段") is True
    assert _requests_lyric_restructure("增加一段桥段，缩短整首") is True
    assert _requests_lyric_restructure("把副歌第一句改成更口语的说法") is False


def test_revision_mood_understands_emotional_feedback():
    from app.services.arrangement import _mood

    assert _mood("高潮更有力量") == "bold"
    assert _mood("不要这么悲伤") == "gentle"
    assert _mood("更有感染力") == "uplifting"


def test_revision_can_keep_existing_accompaniment_direction():
    from app.services.arrangement import Plan
    from app.services.composition import _preserve_accompaniment_direction

    old_plan = Plan(title="旧歌", style="folk", mood="gentle", verse=[1, 5, 6, 4],
                    chorus=[1, 5, 6, 4], motif=[0, 1, 2, 0], lead="nylon",
                    vocal_caption="Keep the acoustic folk accompaniment.")
    revised_plan = Plan(title="新歌", style="pop", mood="bold", verse=[1, 6, 4, 5],
                        chorus=[1, 6, 4, 5], motif=[0, 3, 2, 1], lead="piano",
                        vocal_caption="Make the chorus more powerful.")

    _preserve_accompaniment_direction(revised_plan, old_plan.model_dump())

    assert revised_plan.style == "folk"
    assert revised_plan.lead == "nylon"
    assert revised_plan.vocal_caption == "Keep the acoustic folk accompaniment."
    assert revised_plan.mood == "bold"


def test_natural_language_revision_preserves_unrequested_lyrics():
    original = [
        {"type": "主歌1", "lines": ["窗外落下细雨", "旧车驶过长街"]},
        {"type": "副歌", "lines": ["我仍记得那天", "灯火照亮归途"]},
        {"type": "最终副歌", "lines": ["我仍记得那天", "你已走向明天"]},
    ]
    generated = [
        {"type": section["type"], "lines": [line + "新" for line in section["lines"]]}
        for section in original
    ]

    result = lyrics_service._preserve_unrequested_sections(
        generated, original, "只修改副歌第一句")

    assert result[0] == original[0]
    assert result[1]["lines"] == ["我仍记得那天新", "灯火照亮归途"]
    assert result[2]["lines"] == ["我仍记得那天新", "你已走向明天"]
    assert lyrics_service._revision_scope("把副歌第一句改成更口语的表达", original) == {
        1: {0}, 2: {0}}


def test_natural_language_revision_can_edit_chorus_without_changing_verses():
    original = [
        {"type": "主歌1", "lines": ["夜风经过窗前"]},
        {"type": "副歌", "lines": ["我们走过长夜"]},
        {"type": "最终副歌", "lines": ["我们走过长夜"]},
    ]
    generated = [
        {"type": "主歌1", "lines": ["改写主歌"]},
        {"type": "副歌", "lines": ["改写副歌"]},
        {"type": "最终副歌", "lines": ["改写最终副歌"]},
    ]

    result = lyrics_service._preserve_unrequested_sections(generated, original, "只修改副歌")

    assert result[0] == original[0]
    assert result[1] == generated[1]
    assert result[2]["lines"] == ["改写副歌"]


def test_natural_language_revision_revalidates_merged_lyrics(monkeypatch):
    from app.schemas import SongSpec

    original = {"title": "旧歌", "sections": [
        {"type": "主歌1", "lines": ["窗边旧钟声", "街角换新灯", "我把门推开", "鞋底沾着雨"]},
        {"type": "副歌", "lines": ["我们还记得", "天亮之前"]},
        {"type": "最终副歌", "lines": ["我们还记得", "你走向人海"]},
    ]}
    revised = {"title": "新歌", "sections": [
        {"type": "主歌1", "lines": ["天亮之前", "街角换新灯", "我把门推开", "鞋底沾着雨"]},
        {"type": "副歌", "lines": ["我们还记得", "别处的晴天"]},
        {"type": "最终副歌", "lines": ["我们还记得", "你走向人海"]},
    ]}
    outputs = iter([original, revised])
    monkeypatch.setattr(lyrics_service, "_write_checked", lambda *_args: next(outputs))

    with pytest.raises(ValueError, match="重复了"):
        lyrics_service.generate_vocal(
            SongSpec(project_id="", title="旧歌", topic="", genre="抒情流行"), "简报",
            revision=(original, "只修改主歌1第一句"))


def test_to_pcm16_converts_ace_music_24_bit_pcm():
    source = np.array([-8388608, -256, 0, 256, 8388607, 123456], dtype=np.int32)
    packed = source & 0xFFFFFF
    pcm24 = np.stack((packed & 0xFF, (packed >> 8) & 0xFF, (packed >> 16) & 0xFF), axis=1)
    pcm24 = pcm24.astype(np.uint8).tobytes()
    fmt = struct.pack("<HHIIHH", 1, 2, 48000, 288000, 6, 24)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    chunks += b"data" + struct.pack("<I", len(pcm24)) + pcm24
    data = b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"WAVE" + chunks

    converted = vocal_music._to_pcm16(data)

    with wave.open(io.BytesIO(converted), "rb") as audio:
        assert audio.getsampwidth() == 2
        assert audio.getframerate() == 48000
        assert audio.getnchannels() == 2
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
    assert samples.tolist() == (source >> 8).astype(np.int16).tolist()
    assert vocal_music._decode_wav_samples(data)[2] == 24


def test_audio_validation_reads_24_bit_samples_without_replacing_source_bytes():
    rate = 16000
    source = (np.sin(np.arange(rate * 10) * (2 * np.pi / 80)) * 7000000).astype(np.int32)
    packed = source & 0xFFFFFF
    pcm24 = np.stack((packed & 0xFF, (packed >> 8) & 0xFF, (packed >> 16) & 0xFF), axis=1)
    pcm24 = pcm24.astype(np.uint8).tobytes()
    fmt = struct.pack("<HHIIHH", 1, 1, rate, rate * 3, 3, 24)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    chunks += b"data" + struct.pack("<I", len(pcm24)) + pcm24
    raw_wav = b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"WAVE" + chunks

    info = vocal_music._audio_info(raw_wav)

    assert info["bit_depth"] == 24
    assert info["sample_rate"] == rate
    assert info["duration"] == 10
    assert raw_wav.startswith(b"RIFF")


def test_generate_maps_lyrics_to_ace_music_session(monkeypatch):
    requests = []

    def post(_client, _base, _endpoint, payload):
        requests.append(payload)
        return {"id": "a" * 32}

    def get_json(_client, _base, endpoint, **_kwargs):
        if "/events?" in endpoint:
            return {"events": [{"seq": 1, "event": "status", "status": "complete"}],
                    "status": "complete"}
        if endpoint.endswith("/api/info"):
            return {"flash_precision": "mxfp8"}
        return {"options": {"seed": 42}}

    monkeypatch.setattr(vocal_music, "_post", post)
    monkeypatch.setattr(vocal_music, "_get_json", get_json)
    monkeypatch.setattr(vocal_music, "_download", lambda *_args: b"wav bytes")

    candidates = vocal_music._generate(MagicMock(), "http://music", {
        "prompt": "Mandarin pop", "lyrics": "[Verse 1]\n春风", "audio_duration": 60,
        "bpm": 96, "key_scale": "C major", "time_signature": "6",
    })

    assert requests == [{
        "caption": "Mandarin pop", "lyrics": "[Verse 1]\n春风", "duration": 60,
        "bpm": 96.0, "keyscale": "C major", "timesignature": 6, "seed": -1,
        "streaming": True, "concurrency": 1,
    }]
    assert candidates[0]["audio"] == b"wav bytes"
    assert candidates[0]["provider"] == {
        "session_id": "a" * 32, "model": "ACE Music V1 Flash", "seed": 42,
        "flash_precision": "mxfp8",
    }


def test_generate_sends_empty_lyrics_for_instrumental(monkeypatch):
    requests = []
    monkeypatch.setattr(vocal_music, "_post", lambda _c, _b, _e, payload: (
        requests.append(payload) or {"id": "b" * 32}
    ))
    monkeypatch.setattr(vocal_music, "_get_json", lambda *_args, **_kwargs: {
        "events": [], "status": "complete", "options": {"seed": 7},
        "flash_precision": "mxfp8",
    })
    monkeypatch.setattr(vocal_music, "_download", lambda *_args: b"wav bytes")

    vocal_music._generate(MagicMock(), "http://music", {
        "prompt": "Instrumental piano", "lyrics": "[Instrumental]", "audio_duration": 40,
        "bpm": 120, "key_scale": "C major", "time_signature": "4",
    })

    assert requests[0]["lyrics"] == ""


def test_generate_reports_provider_failure(monkeypatch):
    monkeypatch.setattr(vocal_music, "_post", lambda *_args: {"id": "c" * 32})
    monkeypatch.setattr(vocal_music, "_get_json", lambda *_args, **_kwargs: {
        "events": [{"seq": 1, "event": "error", "message": "model worker failed"}],
        "status": "failed",
    })

    with pytest.raises(ValueError, match="ACE Music生成失败.*model worker failed"):
        vocal_music._generate(MagicMock(), "http://music", {
            "prompt": "Test", "lyrics": "", "audio_duration": 40,
            "bpm": 120, "key_scale": "C major", "time_signature": "4",
        })


def test_render_generates_serial_vocal_sessions_and_selects_best_match(monkeypatch):
    params = {"lyrics": "[Verse 1]\n你好", "vocal_language": "zh", "audio_duration": 20}
    candidates = iter([
        {"audio": b"first", "provider": {"seed_value": "101"}},
        {"audio": b"second", "provider": {"seed_value": "202"}},
    ])
    requests = []
    session = MagicMock()
    session.__enter__.return_value = session
    monkeypatch.setattr(vocal_music, "engine_available", lambda: True)
    monkeypatch.setattr(vocal_music.vocal_qc, "available", lambda: True)
    monkeypatch.setattr(vocal_music, "_session", lambda: session)
    monkeypatch.setattr(vocal_music, "_url", lambda: "http://music")
    monkeypatch.setattr(vocal_music, "_get_json", lambda _c, _b, endpoint, **_kwargs: (
        {"service": "acemusic"} if endpoint == "/api/identity" else
        {"readiness": "ready", "flash_precision": "mxfp8"}
    ))
    def generate(_client, _base, request):
        requests.append(request)
        return [next(candidates)]

    monkeypatch.setattr(vocal_music, "_generate", generate)
    monkeypatch.setattr(vocal_music, "_audio_info", lambda _data: {"duration": 20})
    monkeypatch.setattr(vocal_music, "_to_pcm16", lambda data: data)
    monkeypatch.setattr(vocal_music.vocal_qc, "transcribe", lambda data, _language: data.decode())
    monkeypatch.setattr(vocal_music.vocal_qc, "check", lambda _lyrics, text: {
        "passed": True, "match": 0.95 if text == "first" else 1.0, "failed_line": None
    })

    audio, info = vocal_music._render(params, audio_kind="vocal_mix", lyrics={"sections": []})

    assert audio == b"second"
    assert info["generation"]["candidate_index"] == 2
    assert info["generation"]["provider_result"]["seed_value"] == "202"
    assert len(requests) == 2
    assert all(request["lyrics"] == params["lyrics"] for request in requests)
    assert [item["candidate_index"] for item in info["generation"]["candidate_evaluations"]] == [1, 2]
    assert info["generation"]["candidates_generated"] == 2


def test_render_skips_candidate_with_invalid_audio_and_keeps_screening(monkeypatch):
    params = {"lyrics": "[Verse 1]\n你好", "vocal_language": "zh", "audio_duration": 20}
    candidates = iter([
        {"audio": b"broken", "provider": {"session_id": "a" * 32, "seed": 101}},
        {"audio": b"valid", "provider": {"session_id": "b" * 32, "seed": 202}},
    ])
    session = MagicMock()
    session.__enter__.return_value = session
    monkeypatch.setattr(vocal_music, "engine_available", lambda: True)
    monkeypatch.setattr(vocal_music.vocal_qc, "available", lambda: True)
    monkeypatch.setattr(vocal_music, "_session", lambda: session)
    monkeypatch.setattr(vocal_music, "_url", lambda: "http://music")
    monkeypatch.setattr(vocal_music, "_get_json", lambda _c, _b, endpoint, **_kwargs: (
        {"service": "acemusic"} if endpoint == "/api/identity" else
        {"readiness": "ready", "flash_precision": "mxfp8"}
    ))
    monkeypatch.setattr(vocal_music, "_generate", lambda *_args: [next(candidates)])

    def audio_info(data):
        if data == b"broken":
            raise ValueError("invalid WAV")
        return {"duration": 20}

    monkeypatch.setattr(vocal_music, "_audio_info", audio_info)
    monkeypatch.setattr(vocal_music, "_to_pcm16", lambda data: data)
    monkeypatch.setattr(vocal_music.vocal_qc, "transcribe", lambda data, _language: data.decode())
    monkeypatch.setattr(vocal_music.vocal_qc, "check", lambda *_args: {
        "passed": True, "match": 1.0, "failed_line": None
    })

    audio, info = vocal_music._render(params, audio_kind="vocal_mix", lyrics={"sections": []})

    assert audio == b"valid"
    evaluations = info["generation"]["candidate_evaluations"]
    assert evaluations[0]["generated"] is True
    assert evaluations[0]["passed"] is False
    assert evaluations[0]["error"] == "invalid WAV"
    assert evaluations[0]["session_id"] == "a" * 32
    assert evaluations[0]["seed"] == 101
    assert evaluations[1]["passed"] is True
    assert info["generation"]["candidates_generated"] == 2


def test_render_keeps_original_wav_and_sends_pcm16_analysis_copy_to_asr(monkeypatch):
    original_audio = b"source 24-bit WAV bytes"
    candidates = iter([
        {"audio": original_audio, "provider": {"session_id": "d" * 32, "seed": 303}},
        {"audio": b"later candidate", "provider": {"session_id": "e" * 32, "seed": 404}},
    ])
    session = MagicMock()
    session.__enter__.return_value = session
    monkeypatch.setattr(vocal_music, "engine_available", lambda: True)
    monkeypatch.setattr(vocal_music.vocal_qc, "available", lambda: True)
    monkeypatch.setattr(vocal_music, "_session", lambda: session)
    monkeypatch.setattr(vocal_music, "_url", lambda: "http://music")
    monkeypatch.setattr(vocal_music, "_get_json", lambda _c, _b, endpoint, **_kwargs: (
        {"service": "acemusic"} if endpoint == "/api/identity" else
        {"readiness": "ready", "flash_precision": "mxfp8"}
    ))
    monkeypatch.setattr(vocal_music, "_generate", lambda *_args: [next(candidates)])
    monkeypatch.setattr(vocal_music, "_audio_info", lambda _data: {"duration": 20})
    monkeypatch.setattr(vocal_music, "_to_pcm16", lambda _data: b"ASR PCM16 copy")
    transcribed = []
    monkeypatch.setattr(vocal_music.vocal_qc, "transcribe", lambda data, _language: (
        transcribed.append(data) or "recognized lyrics"
    ))
    monkeypatch.setattr(vocal_music.vocal_qc, "check", lambda *_args: {
        "passed": True, "match": 1.0, "failed_line": None
    })

    audio, _ = vocal_music._render(
        {"lyrics": "lyrics", "vocal_language": "zh", "audio_duration": 20},
        audio_kind="vocal_mix", lyrics={"sections": []})

    assert audio == original_audio
    assert transcribed == [b"ASR PCM16 copy", b"ASR PCM16 copy"]


def test_audio_measurements_parse_ebur128_and_report_signal_properties():
    parsed = _parse_loudness(
        "t: 0.1 I: -70.0 LUFS LRA: 0.0 LU\nSummary:\n"
        "Integrated loudness:\nI: -15.5 LUFS\n"
        "Loudness range:\nLRA: 8.6 LU\nTrue peak:\nPeak: -1.0 dBFS"
    )
    samples = np.full((4800, 2), 0.25, dtype=np.float32)

    measured = measure_samples(samples, 48000)

    assert parsed == {"integrated_lufs": -15.5, "loudness_range_lu": 8.6,
                      "true_peak_dbtp": -1.0}
    assert measured["sample_rate_hz"] == 48000
    assert measured["channels"] == 2
    assert measured["sample_peak_dbfs"] == -12.041
    assert measured["samples_outside_full_scale"] == 0
