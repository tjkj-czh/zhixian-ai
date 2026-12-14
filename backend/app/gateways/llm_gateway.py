"""OpenAI-compatible model calls, scoped telemetry, retries and circuit breaking."""
import json
import logging
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

import requests
from cryptography.fernet import InvalidToken
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ..core.config import settings
from ..core.database import SessionLocal
from ..domain.models import LLMProviderConfig, ModelCapability
from .provider_connection import ProviderConnectionError, credential_cipher, request_json

log = logging.getLogger(__name__)
_observer = ContextVar("llm_usage_observer", default=None)


def parse_object(content: str) -> dict:
    if not isinstance(content, str):
        raise ValueError("模型响应格式无效")
    fenced = re.search(r"\x60\x60\x60(?:json)?\s*([\s\S]*?)\x60\x60\x60", content, re.I)
    raw = fenced.group(1).strip() if fenced else content.strip()
    start = raw.find("{")
    if start < 0:
        raise ValueError("模型响应缺少 JSON 对象")
    value, _ = json.JSONDecoder().raw_decode(raw[start:])
    return value


@dataclass
class Provider:
    name: str
    base_url: str
    api_key: str = field(repr=False)
    model: str
    capabilities: set[str] = field(default_factory=lambda: {"json", "chat"})
    enabled: bool = True
    priority: int = 100
    managed_id: str | None = None


class CircuitBreaker:
    def __init__(self, threshold=3, cooldown=60):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.opened_at = 0.0
        self.probing = False
        self.lock = threading.Lock()

    def is_open(self):
        with self.lock:
            return self.failures >= self.threshold and (
                self.probing or time.monotonic() - self.opened_at < self.cooldown)

    def allow(self):
        with self.lock:
            if self.failures < self.threshold:
                return True
            if self.probing or time.monotonic() - self.opened_at < self.cooldown:
                return False
            self.probing = True
            return True

    def record(self, success):
        with self.lock:
            self.probing = False
            self.failures = 0 if success else self.failures + 1
            if self.failures >= self.threshold:
                self.opened_at = time.monotonic()


class LLMError(RuntimeError):
    def __init__(self, code, retryable=False):
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class LLMGateway:
    def __init__(self, *, use_registry=False):
        self.providers = []
        self.breakers = {}
        self.use_registry = use_registry
        if settings.LLM_API_KEY:
            self.register(Provider("primary", settings.LLM_BASE_URL.rstrip("/"), settings.LLM_API_KEY, settings.LLM_MODEL))

    def register(self, provider):
        self.providers.append(provider)
        self.providers.sort(key=lambda p: p.priority)
        self.breakers[provider.name] = CircuitBreaker()

    @contextmanager
    def observe(self, callback):
        token = _observer.set(callback)
        try:
            yield
        finally:
            _observer.reset(token)

    def available(self, model=None):
        return any(p.enabled and (model is None or p.model == model) and not self.breakers[p.name].is_open()
                   for p in self._providers())

    def _providers(self):
        primary = next((p for p in self.providers if p.name == "primary"), None)
        if not self.use_registry:
            return self.providers
        candidates = [p for p in self.providers if p is not primary]
        try:
            with SessionLocal() as db:
                managed = db.scalars(select(LLMProviderConfig).where(
                    LLMProviderConfig.enabled.is_(True), LLMProviderConfig.capability == "chat")).all()
                entries = db.scalars(select(ModelCapability).where(
                    ModelCapability.provider == "gateway",
                ).order_by(ModelCapability.created_at, ModelCapability.id)).all() if primary else []
        except SQLAlchemyError:
            log.warning("Could not read the model registry")
            return candidates
        seen = set()
        for entry in managed:
            try:
                api_key = credential_cipher().decrypt(entry.encrypted_key.encode()).decode()
            except (InvalidToken, ProviderConnectionError):
                continue
            name = "supplier:" + entry.revision
            if name not in self.breakers:
                self.breakers.setdefault(name, CircuitBreaker())
            capabilities = {"chat", "json"} if entry.json_output else {"chat"}
            candidates.append(Provider(name, entry.base_url, api_key, entry.model, capabilities,
                                       priority=-1 if entry.preferred else 110, managed_id=entry.id))
        for entry in entries:
            if entry.model_id in seen:
                continue
            seen.add(entry.model_id)
            name = "primary" if entry.model_id == primary.model else f"registry:{entry.id}"
            if name not in self.breakers:
                self.breakers.setdefault(name, CircuitBreaker())
            candidates.append(Provider(name, primary.base_url, primary.api_key, entry.model_id,
                                       set(entry.capabilities or ["chat"]), entry.enabled, entry.priority))
        if primary and primary.model not in seen:
            candidates.append(primary)
        return sorted(candidates, key=lambda p: (p.priority, p.name))

    def _request(self, provider, data, timeout):
        body = {"model": provider.model, **data}
        if body.get("response_format") == {"type": "json_object"}:
            messages = body["messages"]
            if not any(re.search(r"\bjson\b", str(message.get("content", "")), re.IGNORECASE)
                       for message in messages):
                body["messages"] = [{"role": "system", "content": "Return a valid JSON object."}, *messages]
        try:
            if provider.managed_id:
                code, payload = request_json(provider.base_url, provider.api_key, "/chat/completions", timeout, body)
            else:
                response = requests.post(provider.base_url + "/chat/completions",
                                     headers={"Authorization": "Bearer " + provider.api_key},
                                     json=body, timeout=(min(timeout, 4), timeout))
                code = response.status_code
                payload = response.json() if 200 <= code < 300 else None
        except requests.Timeout:
            raise LLMError("timeout", True) from None
        except requests.RequestException:
            raise LLMError("network", True) from None
        except ProviderConnectionError:
            raise LLMError("network", True) from None
        except ValueError:
            raise LLMError("invalid_response") from None
        if not 200 <= code < 300:
            raise LLMError(f"http_{code}", code == 429 or code >= 500)
        try:
            content = payload["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError
        except (KeyError, IndexError, TypeError, ValueError):
            raise LLMError("invalid_response") from None
        usage = payload.get("usage") or {}
        usage = usage if isinstance(usage, dict) else {}
        return content, {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                         if type(usage.get(k)) is int and usage[k] >= 0}

    def chat(self, messages, capability="chat", temperature=.8, max_tokens=2048, *,
             timeout=None, retries=None, json_object=False, model=None, deadline_seconds=None,
             probe=False, disable_thinking=False):
        candidates = [p for p in self._providers() if (p.enabled or (probe and model == p.model))
                      and capability in p.capabilities and (not json_object or "json" in p.capabilities)
                      and (model is None or p.model == model)
                      and (not probe or p.managed_id is None)]
        if not candidates:
            raise LLMError("unavailable")
        payload = {"messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if json_object:
            payload["response_format"] = {"type": "json_object"}
        limit = settings.LLM_TIMEOUT if timeout is None else timeout
        attempts = (settings.LLM_MAX_RETRIES if retries is None else retries) + 1
        deadline = time.monotonic() + deadline_seconds if deadline_seconds else None
        final = LLMError("circuit_open")
        for provider in candidates:
            request = payload
            if disable_thinking and re.match(r"^deepseek-v4(?:[.-]|$)", provider.model, re.I):
                request = {**payload, "thinking": {"type": "disabled"}}
            breaker = self.breakers[provider.name]
            if not breaker.allow():
                continue
            success = False
            try:
                for attempt in range(attempts):
                    started = time.monotonic()
                    remaining = deadline - started if deadline else limit
                    if remaining <= 0:
                        break
                    event = {"model": provider.model, "provider": provider.name, "capability": capability}
                    try:
                        content, usage = self._request(provider, request, min(limit, remaining))
                        event.update(usage)
                        success = True
                        return content
                    except LLMError as error:
                        final = error
                        event["error"] = error.code
                        if not error.retryable or attempt + 1 == attempts:
                            break
                    finally:
                        event["elapsed_ms"] = round((time.monotonic() - started) * 1000)
                        callback = _observer.get()
                        if callback:
                            callback(event)
                        log.info("Model request %s %s %s ms", provider.name, event.get("error", "ok"), event["elapsed_ms"])
                    delay = min(.5 * 2**attempt, 2)
                    if deadline and deadline - time.monotonic() <= delay:
                        break
                    time.sleep(delay)
            finally:
                breaker.record(success)
        raise final

    def status(self):
        providers = self._providers()
        states = [
            {"name": p.name, "model": p.model, "capabilities": sorted(p.capabilities), "enabled": p.enabled,
             "managed_id": p.managed_id,
             "priority": p.priority, "circuit_open": self.breakers[p.name].is_open(),
             "failures": self.breakers[p.name].failures} for p in providers
        ]
        return {"available": any(p["enabled"] and not p["circuit_open"] for p in states),
                "providers": states, "breaker_failures": sum(p["failures"] for p in states),
                "breaker_open": any(p["circuit_open"] for p in states)}


llm_gateway = LLMGateway(use_registry=True)
