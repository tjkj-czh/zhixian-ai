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


def _run_alembic(dbname: str, revision: str = "head", direction: str = "upgrade") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL"] = _url(dbname)
    env["ENV"] = "test"
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", direction, revision],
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


def test_creation_index_downgrade_reupgrade_preserves_data(migrated_db):
    db = create_engine(_url(migrated_db))
    engine_indexes = lambda: {index["name"] for index in inspect(db).get_indexes("task")}
    try:
        with db.connect() as connection:
            before = connection.scalar(text("SELECT count(*) FROM sys_role"))
        assert {"ix_task_creation_claim", "ix_task_owner_history"} <= engine_indexes()
        result = _run_alembic(migrated_db, "0008_readiness_contract", "downgrade")
        assert result.returncode == 0, result.stderr
        assert not {"ix_task_creation_claim", "ix_task_owner_history"} & engine_indexes()
        with db.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM sys_role")) == before
        result = _run_alembic(migrated_db)
        assert result.returncode == 0, result.stderr
        assert {"ix_task_creation_claim", "ix_task_owner_history"} <= engine_indexes()
    finally:
        db.dispose()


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
            conn.exec_driver_sql("ALTER TABLE voice_profile ALTER COLUMN confidence SET NOT NULL")
            conn.exec_driver_sql("INSERT INTO tenant (id, name, plan, created_at) VALUES ('old-t', 'Legacy', 'free', now())")
            conn.exec_driver_sql("INSERT INTO sys_user (id, tenant_id, username, password_hash, role, is_active, created_at) "
                                 "VALUES ('old-u', 'old-t', 'legacy_user', 'fixture', 'user', true, now())")
            conn.exec_driver_sql("INSERT INTO voice_profile (id, tenant_id, user_id, name, profile_version, source, "
                                 "min_midi, max_midi, features, data_quality, consent_scope, confidence, created_at) "
                                 "VALUES ('old-p', 'old-t', 'old-u', 'Legacy voice', '1.0', 'upload', "
                                 "48, 68, '{}', '{}', '{}', 0.9, now())")
        assert not (NEW_TABLES & set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()

    result = _run_alembic(dbname)
    assert result.returncode == 0, f"历史库补表失败：\n{result.stderr}\n{result.stdout}"
    tables = _table_names(dbname)
    assert NEW_TABLES <= tables, f"历史库未补齐：{NEW_TABLES - tables}"

    engine = create_engine(_url(dbname))
    try:
        from fastapi.testclient import TestClient
        from sqlalchemy.orm import Session
        from app.core.database import get_db
        from app.core.readiness import schema_errors
        from app.main import app

        with engine.connect() as conn:
            assert schema_errors(conn) == []
            assert conn.execute(text("SELECT count(*) FROM sys_role")).scalar() >= 4
            assert conn.execute(text("SELECT count(*) FROM mem_level")).scalar() >= 3
            assert conn.scalar(text("SELECT name FROM voice_profile WHERE id = 'old-p'")) == "Legacy voice"

        def legacy_session():
            with Session(engine) as db:
                yield db

        app.dependency_overrides[get_db] = legacy_session
        try:
            legacy = TestClient(app)
            registered = legacy.post("/api/v1/auth/register", json={"username": "migrated_user", "password": "Acceptance!23"})
            assert registered.status_code == 200
            created = legacy.post("/api/v1/voice/range-test", json={"mode": "manual_assessment", "notes": [48, 60]},
                                  headers={"Authorization": "Bearer " + registered.json()["token"]})
            assert created.status_code == 200, created.text
            assert created.json()["profile"]["confidence"] is None
        finally:
            app.dependency_overrides.pop(get_db, None)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM voice_profile")) == 2
            assert conn.scalar(text("SELECT confidence FROM voice_profile WHERE id = 'old-p'")) == 0.9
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


def test_baseline_is_frozen_without_orm_metadata():
    """0001 必须是固定 DDL 快照，不得依赖运行时 ORM metadata。"""
    src = (ROOT / "alembic" / "versions" / "0001_baseline.py").read_text(encoding="utf-8")
    # 冻结版不得 import 运行时 metadata / ORM 模型
    assert "from app.core.database import Base" not in src, "0001 仍导入运行时 Base"
    assert "from app.domain" not in src and "import models" not in src, \
        "0001 仍导入运行时 ORM 模型"
    assert "Base.metadata" not in src, "0001 仍调用 Base.metadata"
    assert "DDL = [" in src and "op.execute(statement)" in src, \
        "0001 未使用固定 DDL 快照"


def test_stepwise_upgrade_preserves_data():
    """逐版本 0001→0004 升级，且历史数据完整保留。"""
    dbname = "zhixian_stepwise_test"
    _recreate(dbname)
    target = "0001_baseline"
    r = _run_alembic(dbname, target)
    assert r.returncode == 0, f"升级到 {target} 失败：\n{r.stderr}\n{r.stdout}"

    # 在 0001 阶段写入一条租户/用户数据
    engine = create_engine(_url(dbname))
    try:
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO tenant (id, name, plan, created_at) "
                "VALUES ('t_hist', '历史租户', 'free', now())"))
            conn.execute(text(
                "INSERT INTO sys_user (id, tenant_id, username, password_hash, role, is_active, created_at) "
                "VALUES ('u_hist', 't_hist', 'histuser', 'hash', 'user', true, now())"))
    finally:
        engine.dispose()

    for target in ("0002_auth_hardening", "0003_voice_contract", "0004_rbac_membership", "head"):
        r = _run_alembic(dbname, target)
        assert r.returncode == 0, f"升级到 {target} 失败：\n{r.stderr}\n{r.stdout}"

    engine = create_engine(_url(dbname))
    try:
        with engine.connect() as conn:
            assert conn.execute(text(
                "SELECT count(*) FROM sys_user WHERE id = 'u_hist'")).scalar() == 1
            assert conn.execute(text(
                "SELECT username FROM sys_user WHERE id = 'u_hist'")).scalar() == "histuser"
    finally:
        engine.dispose()
