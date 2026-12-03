"""登录限流与可信代理测试（任务书 4.5）。

验证：三维度限流、禁止直接信任 X-Forwarded-For、可信代理白名单、
进程内降级模式的容量上限与惰性清理。
"""
import uuid

from starlette.requests import Request

from app.core.auth import client_ip
from app.core.config import settings
from app.core.rate_limit import LoginRateLimiter


def _req(peer: str, xff: str | None = None) -> Request:
    headers = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode()))
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": headers,
        "client": (peer, 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def test_xff_not_trusted_by_default():
    """默认不采信客户端 X-Forwarded-For，返回 TCP 对端 IP。"""
    old = settings.TRUST_PROXY
    try:
        settings.TRUST_PROXY = False
        r = _req("10.0.0.5", "1.2.3.4")
        assert client_ip(r) == "10.0.0.5"
    finally:
        settings.TRUST_PROXY = old


def test_xff_trusted_only_from_whitelisted_proxy(monkeypatch):
    """仅当对端是可信代理时才采信 XFF，且跳过代理跳取真实客户端。"""
    monkeypatch.setattr(settings, "TRUST_PROXY", True)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", ["10.0.0.1"])

    # 对端不在白名单 → 伪造 XFF 无效
    assert client_ip(_req("10.0.0.5", "1.2.3.4")) == "10.0.0.5"
    # 对端在白名单 → 从右往左跳过可信代理，取客户端 IP
    r = _req("10.0.0.1", "1.2.3.4, 10.0.0.1")
    assert client_ip(r) == "1.2.3.4"
    # 全是可信代理跳 → 回退对端
    r = _req("10.0.0.1", "10.0.0.1, 10.0.0.1")
    assert client_ip(r) == "10.0.0.1"


def test_three_dimensions_independent():
    """账号/IP/全局三维度：账号锁、IP 锁、全局锁各自生效。"""
    rl = LoginRateLimiter(max_attempts=3, window=60, lock_seconds=10,
                          max_keys=100, cleanup_every=1)
    # 账号维度：同一账号 3 次失败后锁定
    for _ in range(3):
        rl.record_failure("1.1.1.1|alice")
    assert rl.retry_after("1.1.1.1|alice") > 0

    # 另一账号同 IP：账号维度未锁，但 IP 维度已锁（1.1.1.1 已 3 次失败）
    assert rl.retry_after("1.1.1.1|bob") > 0

    # 新 IP 新账号：账号/IP 未锁，但全局已 6 次失败；全局阈值默认 200，仍放行
    assert rl.retry_after("9.9.9.9|carol") == 0


def test_global_dimension_blocks_dispersed_attack():
    """分散账号+分散 IP 的爆破被全局维度拦截。"""
    rl = LoginRateLimiter(max_attempts=3, window=60, lock_seconds=10,
                          max_keys=1000, cleanup_every=1)
    rl._global_max = 5  # 收紧全局阈值便于测试
    for i in range(5):
        rl.record_failure(f"10.0.0.{i}|user{i}")
    assert rl.retry_after("10.0.1.99|newuser") > 0


def test_memory_limiter_capacity_bound():
    """进程内降级模式键数量有上限，不会无界增长。"""
    rl = LoginRateLimiter(max_attempts=50, window=60, lock_seconds=10,
                          max_keys=20, cleanup_every=1)
    for i in range(100):
        rl.record_failure(f"192.168.1.{i}|u{i}")
    assert len(rl._buckets) <= 20
