"""服务层：音频分析、歌词生成、曲风推荐、创作编排。"""
from .audio_analysis import analyze, analyze_range_test, midi_to_name
from .audio_synth import render as render_audio
from .lyrics_service import generate as generate_lyrics, revise as revise_lyrics
from .recommender import recommend, choose_key
from .composition import compose, revise, activate_version

__all__ = [
    "analyze", "analyze_range_test", "midi_to_name", "render_audio",
    "generate_lyrics", "revise_lyrics", "recommend", "choose_key",
    "compose", "revise", "activate_version",
]
