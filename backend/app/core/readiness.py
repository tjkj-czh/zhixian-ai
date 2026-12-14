"""Production readiness probes for the migrated schema and shared dependencies."""
import asyncio
import logging
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from starlette.concurrency import run_in_threadpool

from .config import settings
from .database import Base, engine
from ..gateways import storage

log = logging.getLogger(__name__)
CRITICAL_TABLES = (
    "tenant", "sys_user", "auth_session", "voice_profile", "voice_sample",
    "storage_cleanup_task", "music_project", "music_version", "music_asset", "task", "llm_provider_config",
)
BACKEND_DIR = Path(__file__).resolve().parents[2]
CONTRACT_CHECK_INTERVAL_SECONDS = 30
CONTRACT_CHECK_MAX_AGE_SECONDS = 60


@dataclass(frozen=True)
class DatabaseContract:
    checked_at: float
    valid: bool


def scripts():
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return ScriptDirectory.from_config(config)


def schema_errors(conn):
    if conn.dialect.name != "postgresql":
        return ["expected PostgreSQL"]
    inspector = inspect(conn)
    errors = []
    migrations = scripts()
    actual_heads = set(MigrationContext.configure(conn).get_current_heads())
    if actual_heads != set(migrations.get_heads()):
        errors.append(f"Alembic heads differ: {sorted(actual_heads)}")
    revision = migrations.get_revision("0006_not_null_drift")
    historical_columns = {}
    for table, column in revision.module.COLUMNS:
        if table not in CRITICAL_TABLES:
            historical_columns.setdefault(table, set()).add(column)

    columns_by_table = inspector.get_multi_columns(
        filter_names=[*CRITICAL_TABLES, *historical_columns],
    )
    primary_keys = inspector.get_multi_pk_constraint(filter_names=CRITICAL_TABLES)
    foreign_keys = inspector.get_multi_foreign_keys(filter_names=CRITICAL_TABLES)
    indexes = inspector.get_multi_indexes(filter_names=CRITICAL_TABLES)
    unique_constraints = inspector.get_multi_unique_constraints(filter_names=CRITICAL_TABLES)
    for table_name in CRITICAL_TABLES:
        table_key = (None, table_name)
        if table_key not in columns_by_table:
            errors.append(f"missing table {table_name}")
            continue
        expected = Base.metadata.tables[table_name]
        columns = {c["name"]: c for c in columns_by_table[table_key]}
        for column in expected.columns:
            actual = columns.get(column.name)
            if actual is None:
                errors.append(f"missing column {table_name}.{column.name}")
                continue
            expected_type = column.type.compile(dialect=conn.dialect)
            actual_type = actual["type"].compile(dialect=conn.dialect)
            if expected_type == "FLOAT":
                expected_type = "DOUBLE PRECISION"
            if expected_type != actual_type:
                errors.append(f"type {table_name}.{column.name}: {actual_type}, expected {expected_type}")
            if actual["nullable"] != column.nullable:
                errors.append(f"nullability {table_name}.{column.name}: {actual['nullable']}, expected {column.nullable}")
        pk = primary_keys[table_key]["constrained_columns"]
        if pk != [c.name for c in expected.primary_key.columns]:
            errors.append(f"primary key {table_name}")
        foreign = {(tuple(f["constrained_columns"]), f["referred_table"], tuple(f["referred_columns"]))
                   for f in foreign_keys[table_key]}
        for fk in expected.foreign_key_constraints:
            key = (tuple(fk.column_keys), fk.referred_table.name, tuple(e.column.name for e in fk.elements))
            if key not in foreign:
                errors.append(f"foreign key {table_name}.{key[0]}")
        signatures = {
            (tuple(i["column_names"]), bool(i["unique"]))
            for i in indexes[table_key] if not i.get("dialect_options", {}).get("postgresql_where")
        }
        signatures.update((tuple(u["column_names"]), True) for u in unique_constraints[table_key])
        for index in expected.indexes:
            wanted = (tuple(c.name for c in index.columns), bool(index.unique))
            if wanted not in signatures:
                errors.append(f"index {table_name}.{wanted[0]}{' unique' if wanted[1] else ''}")
        if table_name == "sys_user" and (("username",), True) not in signatures:
            errors.append("missing globally unique username")
        if table_name == "storage_cleanup_task" and (("status", "next_attempt_at"), False) not in signatures:
            errors.append("missing storage cleanup scheduling index")
        if table_name == "task" and not any(index["name"] == "ix_task_creation_claim" for index in indexes[table_key]):
            errors.append("missing creation queue claim index")

    for table, required in historical_columns.items():
        key = (None, table)
        if key not in columns_by_table:
            errors.append(f"missing historical table {table}")
            continue
        existing = {c["name"]: c for c in columns_by_table[key]}
        errors.extend(f"historical NOT NULL drift {table}.{column}" for column in sorted(required)
                      if column not in existing or existing[column]["nullable"])

    if (None, "sys_user") in columns_by_table:
        invalid = 0
        query = text("SELECT username FROM sys_user").execution_options(yield_per=4096)
        with conn.execute(query) as usernames:
            for username in usernames.scalars():
                if (not isinstance(username, str) or username != unicodedata.normalize("NFKC", username).strip().lower()
                        or not re.fullmatch(r"[a-z0-9_\-\u4e00-\u9fa5.]{2,64}", username)):
                    invalid += 1
        if invalid:
            errors.append(f"{invalid} historic usernames violate normalization")
    return errors


def check_database_contract():
    started_at = monotonic()
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
            errors = schema_errors(conn)
        if errors:
            log.error("Database contract mismatch: %s", "; ".join(errors))
        return DatabaseContract(started_at, not errors)
    except Exception:
        log.exception("Database contract check failed")
        return DatabaseContract(started_at, False)


def validate_startup():
    contract = check_database_contract()
    if not contract.valid:
        raise RuntimeError("PostgreSQL unavailable or database schema invalid. Run alembic upgrade head and verify database connectivity.")
    try:
        storage.check()
    except OSError:
        raise RuntimeError("Configured object storage is not writable or readable") from None
    return contract


async def refresh_database_contract(state):
    while True:
        await asyncio.sleep(CONTRACT_CHECK_INTERVAL_SECONDS)
        state.database_contract = await run_in_threadpool(check_database_contract)


def checks(initialized, contract: DatabaseContract | None):
    failures = []
    if not initialized:
        failures.append("initialization")
    if not contract or not contract.valid or monotonic() - contract.checked_at >= CONTRACT_CHECK_MAX_AGE_SECONDS:
        failures.append("database_contract")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("PostgreSQL readiness failed")
        failures.append("postgresql")
    try:
        storage.check()
    except OSError:
        log.exception("Storage readiness failed")
        failures.append("storage")
    from .rate_limit import login_limiter
    if settings.REDIS_URL and not login_limiter.redis_ready():
        failures.append("redis")
    return failures

