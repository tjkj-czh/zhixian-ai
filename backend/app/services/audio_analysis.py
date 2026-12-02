"""兼容门面：阶段三起真实实现位于 `app.services.pitch`。

保留 `analyze` / `analyze_range_test` / `midi_to_name` 等历史入口，
避免调用方与既有测试一次性大改；新代码应直接依赖 `pitch` 模块。
"""
from __future__ import annotations

from .pitch import (  # noqa: F401  兼容再导出
    ANALYSIS_VERSION,
    AudioLimits,
    AudioRejected,
    AutocorrelationEngine,
    PitchAnalysisEngine,
    WavInfo,
    YinEngine,
    analyze_bytes,
    analyze_live_test,
    analyze_manual,
    freq_to_midi,
    get_engine,
    midi_to_name,
    parse_wav,
    register_descriptor,
)


def analyze(data: bytes, engine: str | None = None) -> dict:
    """上传音频分析（默认 YIN 引擎，保留自相关作为对照）。"""
    return analyze_bytes(data, get_engine(engine) if engine else None)


def analyze_range_test(notes: list[float], brightness: float | None = None) -> dict:
    """人工自评音域。`brightness` 历史参数保留但不再接受伪造值。"""
    return analyze_manual(notes)
