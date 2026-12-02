"""音频分析执行池：有界线程池 + 并发闸门 + 超时。

CPU 密集分析绝不能在事件循环里跑；并发上限与超时均可配置。
多进程部署时每个 worker 各自持有闸门，网关侧仍需限制总并发。
"""
from __future__ import annotations

import asyncio
import functools
import threading
import weakref
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from ..core.config import settings


class AnalysisBusy(RuntimeError):
    """排队超时：当前分析任务已满。"""


class AnalysisTimeout(RuntimeError):
    """分析执行超时。"""


_EXECUTOR: ThreadPoolExecutor | None = None
_EXECUTOR_LOCK = threading.Lock()


def _executor() -> ThreadPoolExecutor:
    """延迟创建：测试与重启场景下 shutdown 后仍可再次使用。"""
    global _EXECUTOR
    if _EXECUTOR is None:
        with _EXECUTOR_LOCK:
            if _EXECUTOR is None:
                _EXECUTOR = ThreadPoolExecutor(
                    max_workers=max(1, settings.AUDIO_ANALYSIS_WORKERS),
                    thread_name_prefix="zx-audio",
                )
    return _EXECUTOR

# Semaphore 绑定事件循环，测试中会创建多个 loop，按 loop 隔离
_SEMS: "weakref.WeakKeyDictionary[Any, asyncio.Semaphore]" = weakref.WeakKeyDictionary()


def _semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _SEMS.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(max(1, settings.AUDIO_ANALYSIS_CONCURRENCY))
        _SEMS[loop] = sem
    return sem


async def run_analysis(fn: Callable[..., Any], *args: Any,
                       timeout: float | None = None, **kwargs: Any) -> Any:
    timeout = timeout or settings.AUDIO_ANALYSIS_TIMEOUT_SECONDS
    sem = _semaphore()
    try:
        await asyncio.wait_for(sem.acquire(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        raise AnalysisBusy("分析任务排队超时，请稍后重试") from exc

    try:
        loop = asyncio.get_running_loop()
        fut = loop.run_in_executor(_executor(), functools.partial(fn, *args, **kwargs))
        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise AnalysisTimeout("音频分析超时，请缩短音频后重试") from exc
    finally:
        sem.release()


def shutdown() -> None:
    global _EXECUTOR
    with _EXECUTOR_LOCK:
        if _EXECUTOR is not None:
            _EXECUTOR.shutdown(wait=False, cancel_futures=True)
            _EXECUTOR = None
