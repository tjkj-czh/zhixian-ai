"""统一 LLM Gateway：能力路由 / 有界重试 / 熔断 / 降级。

设计原则：LLM 只做语言理解与创作辅助；停用 LLM 后专业链路仍可用。
"""
from __future__ import annotations
import time
import threading
from dataclasses import dataclass, field
from typing import Any

import requests

from ..core.config import settings


@dataclass
class Provider:
    name: str
    base_url: str
    api_key: str
    model: str
    capabilities: set[str] = field(default_factory=lambda: {"json", "chat"})
    enabled: bool = True
    priority: int = 100


class CircuitBreaker:
    def __init__(self, threshold: int = 3, cooldown: float = 60.0):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.opened_at = 0.0
        self._lock = threading.Lock()

    def is_open(self) -> bool:
        with self._lock:
            if self.failures >= self.threshold:
                if time.time() - self.opened_at < self.cooldown:
                    return True
                self.failures = 0  # 半开：试探一次
        return False

    def record_success(self):
        with self._lock:
            self.failures = 0

    def record_failure(self):
        with self._lock:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = time.time()


class LLMGateway:
    def __init__(self):
        self.providers: list[Provider] = []
        self.breaker = CircuitBreaker()
        self._register_defaults()

    def _register_defaults(self):
        if settings.LLM_API_KEY:
            self.providers.append(Provider(
                name="primary",
                base_url=settings.LLM_BASE_URL.rstrip("/"),
                api_key=settings.LLM_API_KEY,
                model=settings.LLM_MODEL,
            ))
        # 本地端点可后续通过管理 API 注册

    def register(self, provider: Provider):
        self.providers.append(provider)
        self.providers.sort(key=lambda p: p.priority)

    def available(self) -> bool:
        return bool(self.providers) and not self.breaker.is_open()

    def chat(self, messages: list[dict], capability: str = "chat",
             temperature: float = 0.8, max_tokens: int = 2048) -> str:
        if not self.available():
            raise RuntimeError("LLM_UNAVAILABLE")
        candidates = [p for p in self.providers if p.enabled and capability in p.capabilities]
        if not candidates:
            raise RuntimeError("NO_CAPABLE_PROVIDER")

        last_err = None
        for provider in candidates:
            for attempt in range(settings.LLM_MAX_RETRIES + 1):
                try:
                    resp = requests.post(
                        f"{provider.base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {provider.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": provider.model,
                            "messages": messages,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                        timeout=settings.LLM_TIMEOUT,
                    )
                    if resp.status_code == 429 or resp.status_code >= 500:
                        raise RuntimeError(f"HTTP_{resp.status_code}")
                    resp.raise_for_status()
                    content = resp.json()["choices"][0]["message"]["content"]
                    self.breaker.record_success()
                    return content
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    if attempt < settings.LLM_MAX_RETRIES:
                        time.sleep(0.5 * (2 ** attempt))
            self.breaker.record_failure()
        raise RuntimeError(f"LLM_CALL_FAILED: {last_err}")

    def status(self) -> dict:
        return {
            "available": self.available(),
            "providers": [
                {
                    "name": p.name,
                    "model": p.model,
                    "capabilities": sorted(p.capabilities),
                    "enabled": p.enabled,
                    "priority": p.priority,
                }
                for p in self.providers
            ],
            "breaker_failures": self.breaker.failures,
            "breaker_open": self.breaker.is_open(),
        }


llm_gateway = LLMGateway()
