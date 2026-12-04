"""分析执行池资源约束测试（任务书第六节）。

验证：运行超时后底层线程继续运行、Semaphore 许可不提前释放；
排队超时与运行超时分离；并发上限生效；统计真实采集；关闭可回收。
不依赖真实音频，用受控函数模拟长任务，全部为真实异步行为。
用 asyncio.run 驱动，避免引入 pytest-asyncio 插件依赖。
"""
import asyncio
import io
import threading
import time
import wave

import pytest

from app.core import config
from app.services import analysis_pool as pool
from app.services import analysis_worker
from app.services.pitch import AudioRejected, analyze_bytes


def test_run_timeout_does_not_release_permit_early():
    """运行超时后许可仍被底层任务占用，直到真实完成才释放。"""
    async def scenario():
        pool.shutdown()  # 重置执行器
        pool.start()
        entered = threading.Event()
        release = threading.Event()

        def long_task():
            entered.set()
            release.wait(timeout=5)  # 模拟底层长任务，直到外部放行
            return "done"

        task = asyncio.create_task(
            pool.run_analysis(long_task, timeout=0.05, queue_timeout=1.0))
        await asyncio.wait_for(asyncio.to_thread(entered.wait, 2), timeout=3)
        with pytest.raises(pool.AnalysisTimeout):
            await task

        # 关键：底层仍在跑，许可尚未归还 → 在途计数仍为 1
        assert pool.get_stats()["in_flight"] == 1, pool.get_stats()

        release.set()
        await asyncio.sleep(0.2)
        stats = pool.get_stats()
        assert stats["in_flight"] == 0, stats
        assert stats["completed"] >= 1
        assert stats["run_timeouts"] >= 1

    asyncio.run(scenario())


def test_concurrency_cap_respected():
    """实际运行任务数不超过并发上限。"""
    async def scenario():
        pool.shutdown()
        pool.start()
        active = 0
        peak = 0
        lock = threading.Lock()

        def task():
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.08)
            with lock:
                active -= 1
            return 1

        cap = config.settings.AUDIO_ANALYSIS_CONCURRENCY
        results = await asyncio.gather(
            *[pool.run_analysis(task, timeout=5, queue_timeout=5) for _ in range(cap + 2)]
        )
        assert results == [1] * (cap + 2)
        assert peak <= cap, f"实际并发 {peak} 超过上限 {cap}"

    asyncio.run(scenario())


def test_queue_timeout_raises_busy():
    """排队超时抛 AnalysisBusy，与运行超时区分。"""
    async def scenario():
        pool.shutdown()
        pool.start()
        release = threading.Event()

        def task():
            release.wait(timeout=5)
            return 1

        holders = [asyncio.create_task(pool.run_analysis(task, timeout=10, queue_timeout=10))
                   for _ in range(config.settings.AUDIO_ANALYSIS_CONCURRENCY)]
        await asyncio.sleep(0.1)

        with pytest.raises(pool.AnalysisBusy):
            await pool.run_analysis(task, timeout=10, queue_timeout=0.05)

        release.set()
        await asyncio.gather(*holders)

    asyncio.run(scenario())


def test_stats_snapshot_shape():
    s = pool.get_stats()
    for key in ("submitted", "completed", "queue_timeouts", "run_timeouts",
                "in_flight", "peak_in_flight", "max_concurrency"):
        assert key in s


def test_queue_depth_limit_rejects_when_full(monkeypatch):
    """P0-12：等待队列达到硬上限时立即拒绝，且计入 queue_rejected。"""
    import asyncio

    from app.services import analysis_pool as pool

    monkeypatch.setattr(pool.settings, "AUDIO_ANALYSIS_QUEUE_MAX_DEPTH", 0, raising=False)
    before = pool.get_stats()["queue_rejected"]

    async def _run():
        return await pool.run_analysis(lambda: 1, timeout=5, queue_timeout=5)

    try:
        asyncio.run(_run())
    except pool.AnalysisBusy as exc:
        assert "排队已满" in str(exc)
    else:  # pragma: no cover - 上限为 0 时必拒绝
        raise AssertionError("队列上限为 0 时未拒绝请求")
    assert pool.get_stats()["queue_rejected"] == before + 1


def _reserve_memory(size):
    return len(bytes(size))


def test_production_process_memory_limit_recovers_slot(monkeypatch):
    monkeypatch.setattr(config.settings, "AUDIO_ANALYSIS_WORKER_MEMORY_MB", 192)
    monkeypatch.setattr(config.settings, "AUDIO_ANALYSIS_GLOBAL_CONCURRENCY", 1)
    pool.start()

    # bytes() reserves address space before touching the pages. An RSS sampler
    # alone would let the allocation finish and send the length back.
    with pytest.raises(analysis_worker.SharedPoolBusy, match="内存上限"):
        analysis_worker.run_worker(_reserve_memory, (256 * 1024 ** 2,), {})

    assert analysis_worker.run_worker(abs, (-14,), {}) == 14


def test_production_limit_allows_analysis_dependencies():
    silence = io.BytesIO()
    with wave.open(silence, "wb") as recording:
        recording.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        recording.writeframes(bytes(16000 * 4 * 2))
    with pytest.raises(AudioRejected, match="发声|静音"):
        analysis_worker.run_worker(analyze_bytes, (silence.getvalue(),), {})
