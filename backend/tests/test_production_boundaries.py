"""Regression tests across process, storage, and HTTP boundaries."""
import os
import subprocess
import sys

from sqlalchemy.exc import OperationalError

from app.core import readiness
from app.core.config import settings
from app.core.database import SessionLocal
from app.domain.models import StorageCleanupTask, VoiceProfile, VoiceSample
from app.gateways import storage
from app.services import storage_cleanup

from test_voice_contract import _auth, _register, _upload, _wav


def test_crash_after_database_commit_recovers_on_restart(client, monkeypatch):
    # The parent client remains alive to check the pre-restart state. Its
    # background cleanup task must not consume the crashed child's outbox row.
    monkeypatch.setattr(storage_cleanup, "process_cleanup", lambda: None)
    _, token, _ = _register(client)
    uploaded = _upload(client, token, _wav())
    assert uploaded.status_code == 200
    profile = uploaded.json()["profile"]["id"]
    with SessionLocal() as db:
        key = db.query(VoiceSample).filter_by(profile_id=profile).one().storage_key
    assert storage.path(key).exists()

    crashed = subprocess.run([sys.executable, "-c", """
import os
from fastapi.testclient import TestClient
from app.api.v1 import voice
from app.main import app
voice.process_cleanup = lambda **kwargs: os._exit(74)
TestClient(app).delete('/api/v1/voice/profiles/' + os.environ['ZX_PROFILE'],
                      headers={'Authorization': 'Bearer ' + os.environ['ZX_ACCESS']})
"""], env={**os.environ, "ZX_PROFILE": profile, "ZX_ACCESS": token}, timeout=20)
    assert crashed.returncode == 74
    assert storage.path(key).exists()
    with SessionLocal() as db:
        assert db.get(VoiceProfile, profile) is None
        assert db.query(StorageCleanupTask).filter_by(storage_key=key).one().status == "pending"

    restarted = subprocess.run([sys.executable, "-c", """
import os
import time
from fastapi.testclient import TestClient
from app.gateways import storage
from app.main import app
with TestClient(app) as client:
    assert client.get('/api/health').status_code == 200
    end = time.monotonic() + 10
    while storage.path(os.environ['ZX_KEY']).exists() and time.monotonic() < end:
        time.sleep(0.05)
    assert not storage.path(os.environ['ZX_KEY']).exists()
"""], env={**os.environ, "ZX_KEY": key}, timeout=20)
    assert restarted.returncode == 0
    with SessionLocal() as db:
        assert db.query(StorageCleanupTask).filter_by(storage_key=key).one().status == "done"


def test_database_failure_disables_readiness_only(client, monkeypatch):
    def unavailable():
        raise OperationalError("SELECT 1", {}, OSError("database unavailable"))

    monkeypatch.setattr(readiness.engine, "connect", unavailable)
    assert client.get("/api/health").status_code == 200
    ready = client.get("/api/ready")
    assert ready.status_code == 503
    assert "postgresql" in ready.json()["failed"]


def test_unverified_database_contract_disables_readiness(fresh_client):
    from app.main import app

    original = app.state.database_contract
    now = readiness.monotonic()
    fresh = readiness.DatabaseContract(now, True)
    expired = readiness.DatabaseContract(now - readiness.CONTRACT_CHECK_MAX_AGE_SECONDS, True)
    try:
        for contract in (None, readiness.DatabaseContract(now, False), expired):
            app.state.database_contract = contract
            response = fresh_client.get("/api/ready")
            assert response.status_code == 503
            assert "database_contract" in response.json()["failed"]
            assert fresh_client.get("/api/health").status_code == 200

        app.state.database_contract = fresh
        assert fresh_client.get("/api/ready").status_code == 200
    finally:
        app.state.database_contract = original


def test_chunked_request_is_limited_without_content_length(client, monkeypatch):
    monkeypatch.setattr(settings, "MAX_REQUEST_BYTES", 256)
    def chunks():
        yield b"--voice\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"voice.wav\"\r\n\r\n"
        yield b"0" * 512
        yield b"\r\n--voice--\r\n"
    sent = client.post("/api/v1/voice/upload", content=chunks(),
                       headers={"Content-Type": "multipart/form-data; boundary=voice"})
    assert "content-length" not in sent.request.headers
    assert sent.status_code == 413, sent.text


def test_cross_origin_refresh_preserves_cookie_and_invalid_cookie_is_cleared(fresh_client):
    _register(fresh_client)
    refused = fresh_client.post("/api/v1/auth/refresh", headers={"Origin": "https://other.example"})
    assert refused.status_code == 403
    assert "set-cookie" not in refused.headers
    assert fresh_client.cookies.get(settings.REFRESH_COOKIE_NAME)
    fresh_client.cookies.clear()
    fresh_client.cookies.set(settings.REFRESH_COOKIE_NAME, "invalid", path="/api/v1/auth")
    bad = fresh_client.post("/api/v1/auth/refresh")
    assert bad.status_code == 401
    assert "Max-Age=0" in bad.headers["set-cookie"]

