"""登录限流：进程内滑动窗口。

单实例部署足够；多实例时由网关/Redis 承担同等职责。键为 IP + 规范化用户名，
避免同一出口 IP 下不同账号互相牵连。
"""
from __future__ import annotations

import threading
import time

from .config import settings


class LoginRateLimiter:
    def __init__(self, max_attempts: int | None = None,
                 window: int | None = None, lock_seconds: int | None = None):
        self.max_attempts = max_attempts or settings.LOGIN_MAX_ATTEMPTS
        self.window = window or settings.LOGIN_WINDOW_SECONDS
        self.lock_seconds = lock_seconds or settings.LOGIN_LOCK_SECONDS
        self._hits: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._mutex = threading.Lock()

    def _prune(self, key: str, now: float) -> None:
        hits = [t for t in self._hits.get(key, []) if now - t < self.window]
        if hits:
            self._hits[key] = hits
        else:
            self._hits.pop(key, None)

    def retry_after(self, key: str) -> int:
        """返回剩余锁定秒数，0 表示可继续尝试。"""
        now = time.monotonic()
        with self._mutex:
            until = self._locked_until.get(key, 0)
            if until > now:
                return int(until - now) + 1
            if until:
                self._locked_until.pop(key, None)
            self._prune(key, now)
            return 0

    def record_failure(self, key: str) -> int:
        """记录一次失败，返回剩余锁定秒数（0 表示尚未锁定）。"""
        now = time.monotonic()
        with self._mutex:
            self._prune(key, now)
            hits = self._hits.setdefault(key, [])
            hits.append(now)
            if len(hits) >= self.max_attempts:
                self._locked_until[key] = now + self.lock_seconds
                self._hits[key] = []
                return self.lock_seconds
            return 0

    def reset(self, key: str) -> None:
        with self._mutex:
            self._hits.pop(key, None)
            self._locked_until.pop(key, None)

    def clear(self) -> None:
        with self._mutex:
            self._hits.clear()
            self._locked_until.clear()


login_limiter = LoginRateLimiter()
