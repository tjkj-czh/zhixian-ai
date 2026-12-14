import requests
from uuid import uuid4

import pytest

from app.domain.models import AuditLog, QuotaAccount
from app.gateways.llm_gateway import LLMError, LLMGateway, Provider, parse_object
from app.gateways import provider_connection
from app.services.model_usage import track_usage


def configured():
    gateway = LLMGateway()
    gateway.providers.clear()
    gateway.breakers.clear()
    gateway.register(Provider("one", "https://model.example/v1", "unit-only-credential", "chosen"))
    return gateway


class Reply:
    def __init__(self, code):
        self.status_code = code
    def json(self):
        return {"choices": [{"message": {"content": '{"reply":"你好"}'}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7}}


def test_retry_and_usage(client, db, monkeypatch):
    login = client.post("/api/v1/auth/register", json={"username": "llm_" + uuid4().hex,
                        "password": "Zx!Gateway2026-unit"}).json()["user"]
    gateway = configured()
    codes = iter((429, 200))
    def request(url, **kwargs):
        assert url.endswith("/v1/chat/completions")
        assert kwargs["json"]["model"] == "chosen"
        return Reply(next(codes))
    monkeypatch.setattr(requests, "post", request)
    with track_usage(login["tenant_id"], login["id"], "test"):
        assert parse_object(gateway.chat([], retries=1)) == {"reply": "你好"}
    quota = db.query(QuotaAccount).filter_by(user_id=login["id"]).one()
    assert quota.used == 7
    rows = db.query(AuditLog).filter_by(actor_id=login["id"], action="llm.test").all()
    assert sorted(row.details.get("error", "ok") for row in rows) == ["http_429", "ok"]
    assert all("elapsed_ms" in row.details for row in rows)


def test_model_specific_breaker_and_redaction(monkeypatch):
    gateway = configured()
    def slow(*args, **kwargs):
        raise requests.Timeout("private upstream transport details")
    monkeypatch.setattr(requests, "post", slow)
    for _ in range(3):
        with pytest.raises(LLMError, match="^timeout$"):
            gateway.chat([], retries=0)
    assert gateway.status()["breaker_open"]
    assert not gateway.available(model="other")
    with pytest.raises(LLMError, match="^circuit_open$"):
        gateway.chat([], retries=0)


def test_managed_connections_require_public_addresses(monkeypatch):
    import socket

    def answers(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]

    monkeypatch.setattr(provider_connection.socket, "getaddrinfo", answers)
    with pytest.raises(provider_connection.ProviderConnectionError, match="公网"):
        provider_connection.request_json("https://supplier.example/v1", "fixture", "/models", 1)


def test_json_mode_mentions_json_without_mutating_messages(monkeypatch):
    from importlib import import_module

    gateway_module = import_module("app.gateways.llm_gateway")
    model = Provider("relay", "https://supplier.example/v1", "fixture", "song-text", managed_id="relay")
    requests_sent = []

    def request(base_url, key, endpoint, timeout, body):
        requests_sent.append(body)
        return 200, Reply(200).json()

    monkeypatch.setattr(gateway_module, "request_json", request)
    gateway = LLMGateway()
    prompt = [{"role": "user", "content": 'Reply with {"ok":true}.'}]
    with_json = [{"role": "user", "content": 'Reply with JSON {"ok":true}.'}]
    for messages in (prompt, with_json):
        gateway._request(model, {"messages": messages, "response_format": {"type": "json_object"}}, 3)
    gateway._request(model, {"messages": prompt}, 3)
    assert len(prompt) == 1
    assert requests_sent[0]["messages"][0] == {"role": "system", "content": "Return a valid JSON object."}
    assert requests_sent[0]["messages"][1:] == prompt
    assert requests_sent[1]["messages"] == with_json
    assert requests_sent[2]["messages"] == prompt


def test_managed_connection_pins_tls_address_and_disables_redirect(monkeypatch):
    from contextlib import contextmanager

    class Redirect:
        status = 302

        def close(self):
            pass

    class Pool:
        def urlopen(self, method, path, **kwargs):
            assert method == "GET" and path == "/v1/models"
            assert kwargs["headers"]["Host"] == "supplier.example"
            assert kwargs["redirect"] is False and kwargs["retries"] is False
            return Redirect()

    @contextmanager
    def pool(address, **kwargs):
        assert address == "8.8.8.8"
        assert kwargs["server_hostname"] == kwargs["assert_hostname"] == "supplier.example"
        assert kwargs["cert_reqs"] == "CERT_REQUIRED"
        yield Pool()

    monkeypatch.setattr(provider_connection, "resolve_public_addresses", lambda host: ["8.8.8.8"])
    monkeypatch.setattr(provider_connection.urllib3, "HTTPSConnectionPool", pool)
    assert provider_connection.request_json("https://supplier.example/v1", "fixture", "/models", 1) == (302, None)
