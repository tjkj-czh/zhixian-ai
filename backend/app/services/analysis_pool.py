"""音频分析执行池：有界并发 + 真实任务生命周期绑定 + 可观测性。

关键修复（任务书第六节）：
- 许可（Semaphore）与底层真实任务生命周期绑定：只有在底层 future 真正结束
  时才 release，绝不因 asyncio.wait_for 的运行超时而提前释放。超时后底层线程
  仍在跑，许可继续被占用，因此实际并发数始终 <= 配置上限，不会超时风暴。
- 排队超时（AnalysisBusy）与运行超时（AnalysisTimeout）分离，客户端取消独立处理。
- CPU 密集分析提交到线程池，不阻塞 FastAPI 事件循环；线程池并发上限 +
  Semaphore 在途闸门构成有界队列（超出在途上限的请求在 acquire 处排队，
  受排队超时约束，不会无限堆积）。
- 服务关闭时取消尚未开始的任务，给运行中任务一个受控回收窗口。
- 记录排队长度、分析耗时、超时数、实际在途/峰值资源占用，供运维观测。
"""
from __future__ import annotations

import asyncio
import functools
import threading
import time
import weakref
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any, Callable

from ..core.config import settings
from . import analysis_worker


class AnalysisBusy(RuntimeError):
    """排队超时 / 队列已满：当前分析任务已满。"""


class AnalysisTimeout(RuntimeError):
    """分析执行超时（底层任务仍在受控运行，许可尚未释放）。"""


@dataclass
class PoolStats:
    submitted: int = 0
    completed: int = 0
    queue_timeouts: int = 0
    run_timeouts: int = 0
    cancelled: int = 0
    in_flight: int = 0
    peak_in_flight: int = 0
    waiting: int = 0
    peak_waiting: int = 0
    queue_rejected: int = 0
    total_run_seconds: float = 0.0
    _lock: Any = field(default_factory=threading.Lock, repr=False)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg = self.total_run_seconds / self.completed if self.completed else 0.0
            return {
                "submitted": self.submitted,
                "completed": self.completed,
                "queue_timeouts": self.queue_timeouts,
                "run_timeouts": self.run_timeouts,
                "cancelled": self.cancelled,
                "in_flight": self.in_flight,
                "peak_in_flight": self.peak_in_flight,
                "waiting": self.waiting,
                "peak_waiting": self.peak_waiting,
                "queue_rejected": self.queue_rejected,
                "queue_max_depth": max(0, settings.AUDIO_ANALYSIS_QUEUE_MAX_DEPTH),
                "avg_run_seconds": round(avg, 4),
                "max_concurrency": max(1, settings.AUDIO_ANALYSIS_CONCURRENCY),
            }


STATS = PoolStats()
_SHUTTING_DOWN = False

_EXECUTOR: ThreadPoolExecutor | None = None
_EXECUTOR_LOCK = threading.Lock()
_FUTURES: set[Future] = set()
_FUTURES_LOCK = threading.Lock()


def _executor() -> ThreadPoolExecutor:
    """延迟创建：测试与重启场景下 shutdown 后仍可再次使用。"""
    global _EXECUTOR, _SHUTTING_DOWN
    if _EXECUTOR is None:
        with _EXECUTOR_LOCK:
            if _EXECUTOR is None:
                _SHUTTING_DOWN = False
                _EXECUTOR = ThreadPoolExecutor(
                    max_workers=max(1, settings.AUDIO_ANALYSIS_WORKERS),
                    thread_name_prefix="zx-audio",
                )
    return _EXECUTOR


# Semaphore 绑定事件循环；按 loop 隔离，测试中多个 loop 互不干扰
_SEMS: "weakref.WeakKeyDictionary[Any, asyncio.Semaphore]" = weakref.WeakKeyDictionary()


def _semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _SEMS.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(max(1, settings.AUDIO_ANALYSIS_CONCURRENCY))
        _SEMS[loop] = sem
    return sem


def get_stats() -> dict[str, Any]:
    """供运维/管理端读取的分析池运行指标。"""
    return STATS.snapshot()


def start() -> None:
    global _SHUTTING_DOWN
    _SHUTTING_DOWN = False
    analysis_worker.restart()


async def run_analysis(fn: Callable[..., Any], *args: Any,
                       timeout: float | None = None,
                       queue_timeout: float | None = None, **kwargs: Any) -> Any:
    """在受控线程池中执行 CPU 密集分析。

    - 排队阶段：等待许可，受 queue_timeout 约束；超时抛 AnalysisBusy。
    - 执行阶段：受 timeout 约束；超时抛 AnalysisTimeout，但底层任务继续运行，
      许可在底层 future 完成时由回调释放（绑定真实生命周期）。
    - 客户端取消：底层任务同样继续运行直至完成，许可不提前释放。
    """
    # shutdown 后 _EXECUTOR 置空、_SHUTTING_DOWN 置真；再次提交时由 _executor()
    # 重建执行器并清除标志（重启/测试场景）。仅当执行器仍存在且处于关闭中才拒绝。
    if _SHUTTING_DOWN and (settings.is_production or _EXECUTOR is not None):
        raise AnalysisBusy("服务正在关闭，请稍后重试")

    run_timeout = timeout or settings.AUDIO_ANALYSIS_TIMEOUT_SECONDS
    q_timeout = queue_timeout or settings.AUDIO_ANALYSIS_QUEUE_TIMEOUT_SECONDS
    sem = _semaphore()

    # 1) 排队：先校验等待队列深度（硬上限，P0-12），再获取许可（在途闸门）。
    #    超时或队列已满都直接拒绝，避免内存/连接被无界排队拖垮。
    max_depth = max(0, settings.AUDIO_ANALYSIS_QUEUE_MAX_DEPTH)
    with STATS._lock:
        if STATS.waiting >= max_depth:
            STATS.queue_rejected += 1
            raise AnalysisBusy("分析任务排队已满，请稍后重试")
        STATS.waiting += 1
        STATS.peak_waiting = max(STATS.peak_waiting, STATS.waiting)
    try:
        await asyncio.wait_for(sem.acquire(), timeout=q_timeout)
    except asyncio.TimeoutError as exc:
        with STATS._lock:
            STATS.waiting = max(0, STATS.waiting - 1)
            STATS.queue_timeouts += 1
        raise AnalysisBusy("分析任务排队超时，请稍后重试") from exc
    except asyncio.CancelledError:
        with STATS._lock:
            STATS.waiting = max(0, STATS.waiting - 1)
        raise
    with STATS._lock:
        STATS.waiting = max(0, STATS.waiting - 1)

    loop = asyncio.get_running_loop()
    started = time.monotonic()
    with STATS._lock:
        STATS.submitted += 1
        STATS.in_flight += 1
        STATS.peak_in_flight = max(STATS.peak_in_flight, STATS.in_flight)

    def _finish() -> None:
        """底层真实任务结束时调用：释放许可并记录指标。"""
        with STATS._lock:
            STATS.completed += 1
            STATS.in_flight = max(0, STATS.in_flight - 1)
            STATS.total_run_seconds += time.monotonic() - started
        # release 必须在事件循环线程执行
        if not loop.is_closed():
            loop.call_soon_threadsafe(sem.release)

    try:
        operation = (functools.partial(analysis_worker.run_worker, fn, args, kwargs)
                     if settings.is_production else functools.partial(fn, *args, **kwargs))
        fut: Future = _executor().submit(operation)
    except Exception:
        # 提交失败（关闭中/资源耗尽）：归还许可，不记为真实任务
        with STATS._lock:
            STATS.in_flight = max(0, STATS.in_flight - 1)
        loop.call_soon_threadsafe(sem.release)
        raise

    # 关键：done 回调绑定真实任务生命周期；无论上层 await 是超时还是取消，
    # 许可只在底层 future 完成后才释放。
    with _FUTURES_LOCK:
        _FUTURES.add(fut)

    def completed(done):
        with _FUTURES_LOCK:
            _FUTURES.discard(done)
        _finish()

    fut.add_done_callback(completed)

    # wrap 成 asyncio future，并用 shield 隔离上层取消（cancel 不应中断底层线程）
    wrapped = asyncio.wrap_future(fut)
    try:
        return await asyncio.wait_for(asyncio.shield(wrapped), timeout=run_timeout)
    except analysis_worker.SharedPoolBusy as exc:
        raise AnalysisBusy(str(exc)) from exc
    except asyncio.TimeoutError as exc:
        with STATS._lock:
            STATS.run_timeouts += 1
        raise AnalysisTimeout("音频分析超时，请缩短音频后重试") from exc
    except asyncio.CancelledError:
        with STATS._lock:
            STATS.cancelled += 1
        raise


def shutdown() -> None:
    """服务关闭：标记关闭、取消未开始任务，并给运行中任务受控回收窗口。"""
    global _EXECUTOR, _SHUTTING_DOWN
    _SHUTTING_DOWN = True
    analysis_worker.request_stop()
    with _EXECUTOR_LOCK:
        executor = _EXECUTOR
        _EXECUTOR = None
    if executor is not None:
        # cancel_futures 取消仍在队列中未开始的任务；已运行任务无法强制中断，
        # 用 wait=True 让其自然结束，避免许可/统计悬挂与数据写半截。
        executor.shutdown(wait=False, cancel_futures=True)
        with _FUTURES_LOCK:
            pending = set(_FUTURES)
        wait(pending, timeout=settings.AUDIO_SHUTDOWN_TIMEOUT_SECONDS)
