"""Production readiness probes for the migrated schema and shared dependencies."""
import logging
import re
import unicodedata
from pathlib import Path
from tempfile import TemporaryFile

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from .config import settings
from .database import Base, engine
from ..gateways import storage

log = logging.getLogger(__name__)
CRITICAL_TABLES = (
    "tenant", "sys_user", "auth_session", "voice_profile", "voice_sample",
    "storage_cleanup_task", "music_project", "music_version",
)
BACKEND_DIR = Path(__file__).resolve().parents[2]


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
    for table_name in CRITICAL_TABLES:
        if not inspector.has_table(table_name):
            errors.append(f"missing table {table_name}")
            continue
        expected = Base.metadata.tables[table_name]
        columns = {c["name"]: c for c in inspector.get_columns(table_name)}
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
        pk = inspector.get_pk_constraint(table_name)["constrained_columns"]
        if pk != [c.name for c in expected.primary_key.columns]:
            errors.append(f"primary key {table_name}")
        foreign = {(tuple(f["constrained_columns"]), f["referred_table"], tuple(f["referred_columns"]))
                   for f in inspector.get_foreign_keys(table_name)}
        for fk in expected.foreign_key_constraints:
            key = (tuple(fk.column_keys), fk.referred_table.name, tuple(e.column.name for e in fk.elements))
            if key not in foreign:
                errors.append(f"foreign key {table_name}.{key[0]}")
        indexes = inspector.get_indexes(table_name)
        signatures = {(tuple(i["column_names"]), bool(i["unique"])) for i in indexes if not i.get("dialect_options", {}).get("postgresql_where")}
        signatures.update((tuple(u["column_names"]), True) for u in inspector.get_unique_constraints(table_name))
        for index in expected.indexes:
            wanted = (tuple(c.name for c in index.columns), bool(index.unique))
            if wanted not in signatures:
                errors.append(f"index {table_name}.{wanted[0]}{' unique' if wanted[1] else ''}")
        if table_name == "sys_user" and (("username",), True) not in signatures:
            errors.append("missing globally unique username")
        if table_name == "storage_cleanup_task" and (("status", "next_attempt_at"), False) not in signatures:
            errors.append("missing storage cleanup scheduling index")

    revision = migrations.get_revision("0006_not_null_drift")
    historical_columns = {}
    for table, column in revision.module.COLUMNS:
        if table not in CRITICAL_TABLES:
            historical_columns.setdefault(table, set()).add(column)
    for table, required in historical_columns.items():
        if not inspector.has_table(table):
            errors.append(f"missing historical table {table}")
            continue
        existing = {c["name"]: c for c in inspector.get_columns(table)}
        errors.extend(f"historical NOT NULL drift {table}.{column}" for column in sorted(required)
                      if column not in existing or existing[column]["nullable"])

    if inspector.has_table("sys_user"):
        invalid = 0
        for username in conn.execute(text("SELECT username FROM sys_user")).scalars():
            if (not isinstance(username, str) or username != unicodedata.normalize("NFKC", username).strip().lower()
                    or not re.fullmatch(r"[a-z0-9_\-\u4e00-\u9fa5.]{2,64}", username)):
                invalid += 1
        if invalid:
            errors.append(f"{invalid} historic usernames violate normalization")
    return errors


def checks(initialized):
    failures = []
    if not initialized:
        failures.append("initialization")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            errors = schema_errors(conn)
            if errors:
                log.error("Database contract mismatch: %s", "; ".join(errors))
                failures.append("database_contract")
    except Exception:
        log.exception("PostgreSQL readiness failed")
        failures.append("postgresql")
    try:
        with TemporaryFile(dir=storage.root) as file:
            file.write(b"ready")
            file.seek(0)
            if file.read() != b"ready":
                raise OSError("storage verification failed")
    except OSError:
        log.exception("Storage readiness failed")
        failures.append("storage")
    if settings.MULTI_INSTANCE:
        from .rate_limit import login_limiter
        if not login_limiter.redis_ready():
            failures.append("redis")
    return failures

