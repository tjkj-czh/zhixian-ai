"""Alembic 迁移测试：真实 PostgreSQL（项目已移除 SQLite）。

覆盖：空库全量 upgrade、重复执行幂等、历史库补齐 RBAC/日志/会员表、
重复用户名阻断、SQLite 配置拒绝启动。
"""
import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE_URL = os.environ["DATABASE_URL"]
MIG_DB = "zhixian_migration_test"

NEW_TABLES = {
    "sys_role", "sys_menu", "sys_role_menu", "sys_user_role",
    "sys_login_log", "sys_oper_log",
    "mem_level", "mem_subscription", "mem_order",
}


def _url(dbname: str) -> str:
    return make_url(BASE_URL).set(database=dbname).render_as_string(hide_password=False)


def _admin_engine():
    return create_engine(_url("postgres"), isolation_level="AUTOCOMMIT")


def _recreate(dbname: str) -> None:
    engine = _admin_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = :n AND pid <> pg_backend_pid()"
            ), {"n": dbname})
            conn.execute(text(f'DROP DATABASE IF EXISTS "{dbname}"'))
            conn.execute(text(f'CREATE DATABASE "{dbname}"'))
    finally:
        engine.dispose()


def _run_alembic(dbname: str, revision: str = "head") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL"] = _url(dbname)
    env["ENV"] = "test"
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", revision],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=240,
    )


def _table_names(dbname: str) -> set[str]:
    engine = create_engine(_url(dbname))
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def migrated_db():
    _recreate(MIG_DB)
    result = _run_alembic(MIG_DB)
    assert result.returncode == 0, f"alembic upgrade head 失败：\n{result.stderr}\n{result.stdout}"
    yield MIG_DB


def test_alembic_upgrade_head_on_empty_database(migrated_db):
    tables = _table_names(migrated_db)
    assert NEW_TABLES <= tables, f"缺少标准权限/日志/会员表：{NEW_TABLES - tables}"
    assert "alembic_version" in tables
    assert "auth_session" in tables

    engine = create_engine(_url(migrated_db))
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM sys_role")).scalar() >= 4
            assert conn.execute(text("SELECT count(*) FROM sys_menu")).scalar() >= 20
            assert conn.execute(text("SELECT count(*) FROM sys_role_menu")).scalar() > 0
            assert conn.execute(text("SELECT count(*) FROM mem_level")).scalar() >= 3
            indexes = {r[0] for r in conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'sys_user'"))}
            assert "ux_sys_user_username" in indexes
    finally:
        engine.dispose()


def test_alembic_is_idempotent(migrated_db):
    result = _run_alembic(migrated_db)
    assert result.returncode == 0, f"重复执行失败：\n{result.stderr}\n{result.stdout}"
    assert NEW_TABLES <= _table_names(migrated_db)


def test_alembic_backfills_legacy_database():
    """模拟用户核实到的历史库：只有 12 张业务表，没有角色/菜单/日志/会员。"""
    dbname = "zhixian_legacy_test"
    _recreate(dbname)
    from app.core.database import Base
    from app.domain import models  # noqa: F401
    engine = create_engine(_url(dbname))
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            for table in NEW_TABLES:
                conn.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
        assert not (NEW_TABLES & set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()

    result = _run_alembic(dbname)
    assert result.returncode == 0, f"历史库补表失败：\n{result.stderr}\n{result.stdout}"
    tables = _table_names(dbname)
    assert NEW_TABLES <= tables, f"历史库未补齐：{NEW_TABLES - tables}"

    engine = create_engine(_url(dbname))
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM sys_role")).scalar() >= 4
            assert conn.execute(text("SELECT count(*) FROM mem_level")).scalar() >= 3
    finally:
        engine.dispose()


def test_duplicate_username_blocks_migration():
    """历史重复用户名必须阻断迁移，且不得擅自删除用户数据。"""
    path = ROOT / "alembic" / "versions" / "0002_auth_hardening.py"
    spec = importlib.util.spec_from_file_location("mig0002", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    engine = create_engine(_url("postgres"))
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TEMP TABLE sys_user (username TEXT)"))
            conn.execute(text("INSERT INTO sys_user (username) VALUES (' Alice '), ('alice')"))
            with pytest.raises(RuntimeError, match="重复用户名"):
                module._assert_no_duplicate_usernames(conn)
    finally:
        engine.dispose()


def test_sqlite_database_url_is_rejected():
    """去除 SQLite：任何以 sqlite 开头的配置都必须在启动期被拒绝。"""
    env = os.environ.copy()
    env["DATABASE_URL"] = "sqlite:///./legacy.db"
    result = subprocess.run(
        [sys.executable, "-c", "from app.core.config import Settings; Settings()"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode != 0
    assert "PostgreSQL" in (result.stdout + result.stderr)
