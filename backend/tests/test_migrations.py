"""Alembic migration tests.

These run the real migration script against a throwaway SQLite file rather than only
inspecting ``Base.metadata``, so a migration that has drifted away from the models fails
the build. SQLite is used because the test suite must run without a PostgreSQL server;
PostgreSQL is what Docker Compose provisions for development.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, UniqueConstraint, create_engine, inspect, text

from app.config import get_settings
from app.database import Base

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_ROOT / "alembic.ini"
ALEMBIC_SCRIPTS = BACKEND_ROOT / "alembic"

EXPECTED_TABLES = {
    "universities",
    "users",
    "memberships",
    "conferences",
    "books",
    "documents",
    "document_versions",
    "audit_events",
}


def _alembic_config() -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(ALEMBIC_SCRIPTS))
    return config


@pytest.fixture()
def migrated_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    """Apply ``alembic upgrade head`` to an empty database file and yield its engine."""
    database_path = tmp_path / "migration_check.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", database_url)
    # Settings are cached; the migration must observe the temporary database URL.
    get_settings.cache_clear()

    command.upgrade(_alembic_config(), "head")

    engine = create_engine(database_url)
    try:
        yield engine
    finally:
        engine.dispose()
        get_settings.cache_clear()


def _unique_column_sets_from_database(engine: Engine, table_name: str) -> set[frozenset[str]]:
    inspector = inspect(engine)
    column_sets: set[frozenset[str]] = set()
    for constraint in inspector.get_unique_constraints(table_name):
        column_sets.add(frozenset(constraint["column_names"]))
    for index in inspector.get_indexes(table_name):
        if index.get("unique"):
            column_sets.add(frozenset(index["column_names"]))
    return column_sets


def _unique_column_sets_from_model(table_name: str) -> set[frozenset[str]]:
    table = Base.metadata.tables[table_name]
    column_sets: set[frozenset[str]] = set()
    for column in table.columns:
        if column.unique:
            column_sets.add(frozenset({column.name}))
    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            column_sets.add(frozenset(column.name for column in constraint.columns))
    return column_sets


def test_upgrade_head_creates_every_expected_table(migrated_engine: Engine) -> None:
    tables = set(inspect(migrated_engine).get_table_names())

    assert EXPECTED_TABLES.issubset(tables), EXPECTED_TABLES - tables


def test_migrated_tables_match_the_declared_models(migrated_engine: Engine) -> None:
    inspector = inspect(migrated_engine)

    for table_name in sorted(EXPECTED_TABLES):
        migrated_columns = {column["name"] for column in inspector.get_columns(table_name)}
        model_columns = {column.name for column in Base.metadata.tables[table_name].columns}

        assert migrated_columns == model_columns, f"column drift in {table_name}"


def test_migrated_nullability_matches_the_declared_models(migrated_engine: Engine) -> None:
    inspector = inspect(migrated_engine)

    for table_name in sorted(EXPECTED_TABLES):
        migrated = {c["name"]: c["nullable"] for c in inspector.get_columns(table_name)}
        model = {c.name: c.nullable for c in Base.metadata.tables[table_name].columns}

        for column_name, model_nullable in model.items():
            assert migrated[column_name] == model_nullable, (
                f"nullability drift in {table_name}.{column_name}"
            )


def test_migrated_unique_constraints_match_the_declared_models(migrated_engine: Engine) -> None:
    for table_name in sorted(EXPECTED_TABLES):
        from_database = _unique_column_sets_from_database(migrated_engine, table_name)
        from_model = _unique_column_sets_from_model(table_name)

        assert from_model.issubset(from_database), (
            f"missing unique constraints in {table_name}: {from_model - from_database}"
        )


def test_migrated_foreign_keys_match_the_declared_models(migrated_engine: Engine) -> None:
    inspector = inspect(migrated_engine)

    for table_name in sorted(EXPECTED_TABLES):
        migrated = {
            (fk["constrained_columns"][0], fk["referred_table"])
            for fk in inspector.get_foreign_keys(table_name)
        }
        model = {
            (column.name, list(column.foreign_keys)[0].column.table.name)
            for column in Base.metadata.tables[table_name].columns
            if column.foreign_keys
        }

        assert migrated == model, f"foreign key drift in {table_name}"


def test_there_is_a_single_migration_head() -> None:
    heads = ScriptDirectory.from_config(_alembic_config()).get_heads()

    assert len(heads) == 1, heads


def test_upgrade_preserves_existing_sample_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_path = tmp_path / "preserve_existing.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = _alembic_config()

    command.upgrade(config, "0001_initial_foundation")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO universities (id, name, slug) "
                    "VALUES ('univ-1', 'Sample University', 'sample')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, is_active) "
                    "VALUES ('user-1', 'sample@example.com', 'existing-hash', 1)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO memberships (id, university_id, user_id, role) "
                    "VALUES ('membership-1', 'univ-1', 'user-1', 'owner')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO conferences "
                    "(id, university_id, source_system, source_external_id, title, year, source_payload) "
                    "VALUES ('conference-1', 'univ-1', 'legacy-source', 'legacy-42', "
                    "'Existing Conference', 2025, '{}')"
                )
            )
    finally:
        engine.dispose()

    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            admin_flag = connection.scalar(
                text("SELECT is_platform_admin FROM users WHERE id = 'user-1'")
            )
            conference = connection.execute(
                text(
                    "SELECT university_id, source_system, source_external_id, title, year, is_active "
                    "FROM conferences WHERE id = 'conference-1'"
                )
            ).one()
            assert admin_flag in (False, 0)
            assert connection.scalar(
                text("SELECT is_active FROM universities WHERE id = 'univ-1'")
            ) in (True, 1)
            assert tuple(conference) == (
                "univ-1",
                "legacy-source",
                "legacy-42",
                "Existing Conference",
                2025,
                True,
            )
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.mark.parametrize("protected_data", ["platform_admin", "manual_conference"])
def test_downgrade_refuses_to_discard_new_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    protected_data: str,
) -> None:
    database_path = tmp_path / f"downgrade_guard_{protected_data}.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = _alembic_config()
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO universities (id, name, slug) "
                    "VALUES ('univ-1', 'Sample University', 'sample')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, is_active, is_platform_admin) "
                    "VALUES ('user-1', 'sample@example.com', 'hash', 1, :is_admin)"
                ),
                {"is_admin": protected_data == "platform_admin"},
            )
            if protected_data == "manual_conference":
                connection.execute(
                    text(
                        "INSERT INTO conferences "
                        "(id, university_id, source_system, source_external_id, title, year, source_payload) "
                        "VALUES ('conference-1', 'univ-1', NULL, NULL, 'Manual Conference', 2026, '{}')"
                    )
                )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match="Cannot downgrade"):
        command.downgrade(config, "0001_initial_foundation")
    get_settings.cache_clear()


def test_downgrade_base_removes_every_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_path = tmp_path / "downgrade_check.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = _alembic_config()

    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = create_engine(database_url)
    try:
        remaining = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
        get_settings.cache_clear()

    assert remaining.isdisjoint(EXPECTED_TABLES), remaining


@pytest.mark.parametrize("inactive_record", ["university", "conference"])
def test_status_migration_downgrade_refuses_to_discard_inactive_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inactive_record: str,
) -> None:
    database_path = tmp_path / f"inactive_downgrade_{inactive_record}.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = _alembic_config()
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO universities (id, name, slug, is_active) "
                    "VALUES ('univ-1', 'Sample University', 'sample', :is_active)"
                ),
                {"is_active": inactive_record != "university"},
            )
            if inactive_record == "conference":
                connection.execute(
                    text(
                        "INSERT INTO conferences "
                        "(id, university_id, source_system, source_external_id, title, year, "
                        "source_payload, is_active) "
                        "VALUES ('conference-1', 'univ-1', NULL, NULL, 'Sample Conference', "
                        "2026, '{}', 0)"
                    )
                )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match="Cannot downgrade"):
        command.downgrade(config, "0002_platform_admin_manual_conferences")
    get_settings.cache_clear()
