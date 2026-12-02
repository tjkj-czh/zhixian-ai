"""测试夹具：使用独立 SQLite 库，绝不触碰 .env 里的 PostgreSQL。"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DB_PATH = ROOT / "test_zhixian.db"
if DB_PATH.exists():
    DB_PATH.unlink()

STORAGE_DIR = pathlib.Path(os.environ.get("TEMP", "/tmp")) / "zx_test_storage"

# 必须在 import app 之前覆盖，settings 在导入时读取环境变量
os.environ["DATABASE_URL"] = "sqlite:///" + DB_PATH.as_posix()
os.environ["STORAGE_ROOT"] = STORAGE_DIR.as_posix()
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-32bytes")

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if DB_PATH.exists():
        try:
            DB_PATH.unlink()
        except OSError:
            pass
    if STORAGE_DIR.exists():
        import shutil
        shutil.rmtree(STORAGE_DIR, ignore_errors=True)


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
