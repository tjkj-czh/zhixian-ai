"""Focused tests for the V1.1 music-engine request and measurement changes."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest

from app.gateways import vocal_music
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


def test_vocal_input_builds_structure_without_fixed_vocal_restrictions(monkeypatch):
    monkeypatch.setattr(vocal_music.settings, "MUSIC_VOCAL_BATCH_SIZE", 2)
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


def test_instrumental_request_uses_supported_marker_and_preserves_brief(monkeypatch):
    monkeypatch.setattr(vocal_music.settings, "MUSIC_VOCAL_BATCH_SIZE", 2)
    brief = "一段雨夜城市里逐渐释然的钢琴与弦乐纯音乐"

    params = vocal_music._instrumental_input(_spec(meter="6/8", tempo=120), _plan("cinematic"), brief)

    assert params["lyrics"] == "[Instrumental]"
    assert "rainy city" not in params["prompt"]
    assert brief in params["prompt"]
    assert params["time_signature"] == "6"
    assert params["audio_duration"] == vocal_music._instrumental_duration(_spec(meter="6/8", tempo=120))
    assert "instrumental" not in params


def test_duration_estimate_uses_consistent_compound_meter_pulse():
    spec = _spec(meter="6/8", tempo=120)

    assert vocal_music._beats_per_bar(spec.meter) == 2
    assert vocal_music._instrumental_duration(spec) == 40


@pytest.mark.parametrize(
    ("model", "attempt", "steps", "guidance", "shift", "method"),
    [
        ("acestep-v15-turbo", 1, 8, 7.0, 3.0, "ode"),
        ("acestep-v15-base", 2, 32, 8.0, 1.0, "sde"),
    ],
)
def test_effective_request_records_model_specific_parameters(
    model, attempt, steps, guidance, shift, method
):
    request = vocal_music._effective_request({"prompt": "test"}, model, attempt)

    assert request["inference_steps"] == steps
    assert request["guidance_scale"] == guidance
    assert request["shift"] == shift
    assert request["infer_method"] == method


def test_generate_preserves_provider_seed_and_model_metadata(monkeypatch):
    results = [
        {"lyrics": "[Instrumental]", "file": "/v1/audio?path=a.wav", "seed_value": "123",
         "dit_model": "acestep-v15-turbo", "lm_model": "acestep-5Hz-lm-0.6B"}
    ]
    responses = [
        {"task_id": "task-1"},
        [{"task_id": "task-1", "status": 1, "result": json.dumps(results)}],
    ]
    monkeypatch.setattr(vocal_music, "_post", lambda *_args, **_kwargs: responses.pop(0))
    monkeypatch.setattr(vocal_music, "_download", lambda *_args: b"wav bytes")
    monkeypatch.setattr(vocal_music, "_to_pcm16", lambda data: data)

    candidates = vocal_music._generate(MagicMock(), "http://music", {"lyrics": "[Instrumental]"})

    assert candidates == [{"audio": b"wav bytes", "provider": {
        "seed_value": "123", "dit_model": "acestep-v15-turbo", "lm_model": "acestep-5Hz-lm-0.6B"
    }}]


def test_generate_rejects_malformed_candidate_payload(monkeypatch):
    responses = [
        {"task_id": "task-1"},
        [{"task_id": "task-1", "status": 1, "result": json.dumps({"bad": "shape"})}],
    ]
    monkeypatch.setattr(vocal_music, "_post", lambda *_args, **_kwargs: responses.pop(0))

    with pytest.raises(ValueError, match="无效的候选列表"):
        vocal_music._generate(MagicMock(), "http://music", {"lyrics": "[Instrumental]"})


def test_render_selects_best_lyric_match_in_a_candidate_batch(monkeypatch):
    params = {"lyrics": "[Verse 1]\n你好", "vocal_language": "zh", "audio_duration": 20}
    candidates = [
        {"audio": b"first", "provider": {"seed_value": "101"}},
        {"audio": b"second", "provider": {"seed_value": "202"}},
    ]
    session = MagicMock()
    session.__enter__.return_value = session
    monkeypatch.setattr(vocal_music, "engine_available", lambda: True)
    monkeypatch.setattr(vocal_music.vocal_qc, "available", lambda: True)
    monkeypatch.setattr(vocal_music, "_session", lambda: session)
    monkeypatch.setattr(vocal_music, "_url", lambda: "http://music")
    monkeypatch.setattr(vocal_music, "_health", lambda *_args: {"loaded_model": "turbo"})
    monkeypatch.setattr(vocal_music, "_generate", lambda *_args: candidates)
    monkeypatch.setattr(vocal_music, "_audio_info", lambda _data: {"duration": 20})
    monkeypatch.setattr(vocal_music.vocal_qc, "transcribe", lambda data, _language: data.decode())
    monkeypatch.setattr(vocal_music.vocal_qc, "check", lambda _lyrics, text: {
        "passed": True, "match": 0.95 if text == "first" else 1.0, "failed_line": None
    })

    audio, info = vocal_music._render(params, audio_kind="vocal_mix", lyrics={"sections": []})

    assert audio == b"second"
    assert info["generation"]["candidate_index"] == 2
    assert info["generation"]["provider_result"]["seed_value"] == "202"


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
