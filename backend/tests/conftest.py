"""测试夹具：全量真实 PostgreSQL，项目已移除 SQLite。

- 显式 `ZX_TEST_PG_URL` 优先（CI 必填）
- 本地未设置时，从 .env 的 DATABASE_URL 派生 `zhixian_test`，绝不触碰业务库
- 库名必须包含 test，否则拒绝执行，防止误删业务数据
"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _resolve_pg_url() -> str:
    from sqlalchemy.engine import make_url

    explicit = os.environ.get("ZX_TEST_PG_URL", "").strip()
    base = explicit
    if not base:
        env_file = ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("DATABASE_URL="):
                    base = stripped.split("=", 1)[1].strip()
                    break
    if not base:
        base = os.environ.get("DATABASE_URL", "")
    if not base.startswith("postgresql"):
        raise RuntimeError(
            "测试必须使用 PostgreSQL：请设置 ZX_TEST_PG_URL，或在 .env 中配置 DATABASE_URL"
        )
    url = make_url(base)
    if not explicit:
        url = url.set(database="zhixian_test")
    dbname = url.database or ""
    if "test" not in dbname.lower():
        raise RuntimeError(
            f"测试库名必须包含 test，当前为 {dbname!r}，拒绝执行以防误删业务库"
        )
    return url.render_as_string(hide_password=False)


DB_URL = _resolve_pg_url()


def _ensure_database() -> None:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = make_url(DB_URL)
    admin = create_engine(
        url.set(database="postgres").render_as_string(hide_password=False),
        isolation_level="AUTOCOMMIT",
    )
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :n"),
                {"n": url.database},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    finally:
        admin.dispose()


_ensure_database()

STORAGE_DIR = pathlib.Path(os.environ.get("TEMP", "/tmp")) / "zx_test_storage"

# 必须在 import app 之前覆盖，settings 在导入时读取环境变量
os.environ["DATABASE_URL"] = DB_URL
os.environ["ENV"] = "test"
os.environ["STORAGE_ROOT"] = STORAGE_DIR.as_posix()
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-32bytes")
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "15"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.rate_limit import login_limiter  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    """全量用例共用真实 PostgreSQL 表结构，单独跑任一测试文件也能建表。"""
    Base.metadata.drop_all(bind=engine, checkfirst=True)
    Base.metadata.create_all(bind=engine)
    from app.core.membership import ensure_member_seed
    from app.core.rbac import backfill_user_roles, ensure_rbac_seed
    seed_db = SessionLocal()
    try:
        ensure_rbac_seed(seed_db)
        backfill_user_roles(seed_db)
        ensure_member_seed(seed_db)
    finally:
        seed_db.close()
    yield
    Base.metadata.drop_all(bind=engine, checkfirst=True)
    engine.dispose()


@pytest.fixture(scope="session")
def client(_schema):
    with TestClient(app) as c:
        yield c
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


@pytest.fixture()
def fresh_client():
    """独立 Cookie 罐的客户端，用于验证刷新轮换 / 退出 / 账号切换后的会话行为。"""
    login_limiter.clear()
    with TestClient(app) as c:
        yield c
    login_limiter.clear()


def pytest_configure(config):
    config.addinivalue_line("markers", "pg: 真实 PostgreSQL 集成测试（当前全部用例均在此环境运行）")
