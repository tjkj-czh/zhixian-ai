"""登录限流：账号 / 来源 IP / 全局三维度滑动窗口。

- 生产多实例：配置 REDIS_URL 时用 Redis 共享计数（原子 Lua 脚本），实例间一致。
- 单实例降级：进程内滑动窗口，具备容量上限（LRU 淘汰）与惰性定期清理，
  防止键无界增长；不可达的 Redis 自动降级并记录，绝不把降级当作通过。
- 键格式：调用方传入 "来源IP|规范化用户名"，内部拆分为账号、IP、全局三桶。
"""
from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from typing import Iterable
from fastapi import HTTPException

from .config import settings

log = logging.getLogger("zx.rate_limit")


class LoginRateLimiter:
    def __init__(self, max_attempts: int | None = None,
                 window: int | None = None, lock_seconds: int | None = None,
                 max_keys: int | None = None, cleanup_every: int | None = None):
        self.max_attempts = max_attempts or settings.LOGIN_MAX_ATTEMPTS
        self.window = window or settings.LOGIN_WINDOW_SECONDS
        self.lock_seconds = lock_seconds or settings.LOGIN_LOCK_SECONDS
        self.max_keys = max_keys or settings.LOGIN_LIMITER_MAX_KEYS
        self.cleanup_every = cleanup_every or settings.LOGIN_LIMITER_CLEANUP_EVERY
        self._global_max = settings.LOGIN_GLOBAL_MAX_ATTEMPTS
        self._buckets: "OrderedDict[str, list[float]]" = OrderedDict()
        self._locked_until: dict[str, float] = {}
        self._mutex = threading.Lock()
        self._ops = 0
        # Redis 后端（可选）；构造失败或不可达时降级进程内
        self._redis = None
        self._redis_enabled = False
        self._init_redis()

    # ---------- 可选 Redis 后端 ----------
    def _init_redis(self) -> None:
        url = (settings.REDIS_URL or "").strip()
        if not url:
            return
        try:
            import redis  # type: ignore

            client = redis.Redis.from_url(url, socket_connect_timeout=1,
                                          socket_timeout=1, decode_responses=True)
            client.ping()
            self._redis = client
            self._redis_enabled = True
            log.info("登录限流使用 Redis 共享后端")
        except Exception as exc:  # noqa: BLE001
            log.warning("Redis 限流不可用，降级进程内限流：%s", exc)
            self._redis = None
            self._redis_enabled = False

    @property
    def backend(self) -> str:
        return "redis" if self._redis_enabled else "memory"

    # ---------- 进程内滑动窗口 ----------
    def _prune(self) -> None:
        """惰性清理：过期命中与锁定按时清理；锁定状态不因 hits 清空而误删。"""
        self._ops += 1
        if self._ops % max(1, self.cleanup_every) != 0:
            self._enforce_capacity()
            return
        now = time.monotonic()
        expired = [k for k, hits in self._buckets.items()
                   if not hits or now - hits[-1] >= self.window]
        for k in expired:
            self._buckets.pop(k, None)
        # 锁定只按到期时间清理，与 hits 是否为空无关（触发锁定时 hits 会被清空）
        for k in list(self._locked_until):
            if self._locked_until[k] <= now:
                self._locked_until.pop(k, None)
        self._enforce_capacity()

    def _enforce_capacity(self) -> None:
        while len(self._buckets) > max(1, self.max_keys):
            evicted, _ = self._buckets.popitem(last=False)
            self._locked_until.pop(evicted, None)

    def _retry_after_mem(self, key: str, limit: int | None = None) -> int:
        now = time.monotonic()
        until = self._locked_until.get(key, 0)
        if until > now:
            return int(until - now) + 1
        if until:
            self._locked_until.pop(key, None)
        hits = self._buckets.get(key, [])
        hits = [t for t in hits if now - t < self.window]
        if hits:
            self._buckets[key] = hits
            self._buckets.move_to_end(key)
        else:
            self._buckets.pop(key, None)
            return 0
        limit = limit or self.max_attempts
        return self.lock_seconds if len(hits) >= limit else 0

    def _failure_mem(self, key: str, limit: int | None = None) -> int:
        now = time.monotonic()
        hits = [t for t in self._buckets.get(key, []) if now - t < self.window]
        hits.append(now)
        self._buckets[key] = hits
        self._buckets.move_to_end(key)
        limit = limit or self.max_attempts
        if len(hits) >= limit:
            self._locked_until[key] = now + self.lock_seconds
            self._buckets[key] = []
            return self.lock_seconds
        return 0

    # ---------- 维度键 ----------
    @staticmethod
    def _dims(key: str) -> tuple[str, str, str]:
        """从 'ip|username' 拆出账号/来源IP/全局三维键。"""
        ip, _, username = key.partition("|")
        return (f"acct:{username}", f"ip:{ip}", "global")

    # ---------- Redis 原子固定窗口（多实例共享） ----------
    _LUA_FAILURE = """
    local cnt = redis.call('INCR', KEYS[1])
    if cnt == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
    if cnt >= tonumber(ARGV[2]) then
        redis.call('SET', KEYS[2], '1', 'EX', ARGV[3])
        redis.call('DEL', KEYS[1])
        return tonumber(ARGV[3])
    end
    return 0
    """
    _LUA_RETRY = """
    local ttl = redis.call('TTL', KEYS[2])
    if ttl > 0 then return ttl end
    return 0
    """

    def _rk(self, dim: str) -> str:
        return f"zx:rl:{dim}"

    def _rlk(self, dim: str) -> str:
        return f"zx:rl:lock:{dim}"

    def _retry_after_redis(self, dim: str) -> int:
        try:
            return int(self._redis.eval(self._LUA_RETRY, 2,
                                        self._rk(dim), self._rlk(dim)) or 0)
        except Exception as exc:  # noqa: BLE001
            self._degrade_redis(exc)
            with self._mutex:
                return self._retry_after_mem(dim)

    def _failure_redis(self, dim: str, limit: int) -> int:
        try:
            return int(self._redis.eval(
                self._LUA_FAILURE, 2, self._rk(dim), self._rlk(dim),
                self.window, limit, self.lock_seconds) or 0)
        except Exception as exc:  # noqa: BLE001
            self._degrade_redis(exc)
            with self._mutex:
                return self._failure_mem(dim, limit)

    def _degrade_redis(self, exc: Exception) -> None:
        if settings.MULTI_INSTANCE:
            log.error("Shared login limiter unavailable: %s", exc)
            raise HTTPException(503, "共享认证限流暂不可用") from exc
        log.error("Redis 限流运行期失败，降级进程内：%s", exc)
        with self._mutex:
            self._redis_enabled = False
            self._redis = None

    def redis_ready(self) -> bool:
        if not self._redis_enabled:
            self._init_redis()
        try:
            return bool(self._redis and self._redis.ping())
        except Exception:
            return False

    def _require_shared_backend(self):
        if settings.MULTI_INSTANCE and not self._redis_enabled and not self.redis_ready():
            raise HTTPException(503, "共享认证限流暂不可用")

    # ---------- 对外接口 ----------
    def retry_after(self, key: str) -> int:
        """返回任一维度命中锁定的剩余秒数，0 表示放行。"""
        self._require_shared_backend()
        dims = self._dims(key)
        if self._redis_enabled:
            return max(self._retry_after_redis(d) for d in dims)
        with self._mutex:
            self._prune()
            waits = []
            for idx, dim in enumerate(dims):
                limit = self._global_max if idx == 2 else self.max_attempts
                waits.append(self._retry_after_mem(dim, limit))
            return max(waits)

    def record_failure(self, key: str) -> int:
        """三个维度同时记一次失败，返回任一维度触发的最大剩余锁定秒数。"""
        self._require_shared_backend()
        dims = self._dims(key)
        if self._redis_enabled:
            waits = []
            for idx, dim in enumerate(dims):
                limit = self._global_max if idx == 2 else self.max_attempts
                waits.append(self._failure_redis(dim, limit))
            return max(waits)
        with self._mutex:
            self._prune()
            waits = []
            for idx, dim in enumerate(dims):
                limit = self._global_max if idx == 2 else self.max_attempts
                waits.append(self._failure_mem(dim, limit))
            self._enforce_capacity()
            return max(waits)

    def reset(self, key: str) -> None:
        """登录成功后只重置该账号与来源IP维度，全局维度保留（防止分散爆破）。"""
        self._require_shared_backend()
        acct, ip, _ = self._dims(key)
        if self._redis_enabled:
            try:
                for dim in (acct, ip):
                    self._redis.delete(self._rk(dim), self._rlk(dim))
                return
            except Exception as exc:  # noqa: BLE001
                self._degrade_redis(exc)
        with self._mutex:
            for dim in (acct, ip):
                self._buckets.pop(dim, None)
                self._locked_until.pop(dim, None)

    def clear(self) -> None:
        with self._mutex:
            self._buckets.clear()
            self._locked_until.clear()
        if self._redis_enabled:
            try:
                keys = self._redis.keys("zx:rl:*")
                if keys:
                    self._redis.delete(*keys)
            except Exception as exc:  # noqa: BLE001
                self._degrade_redis(exc)


login_limiter = LoginRateLimiter()
