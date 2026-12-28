from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def _prepare_sqlite_dir(url: str) -> None:
    if not url.startswith("sqlite:///"):
        return
    raw_path = url.removeprefix("sqlite:///")
    if raw_path in {"", ":memory:"} or raw_path.startswith("file:"):
        return
    Path(raw_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def build_engine(url: str) -> Engine:
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        _prepare_sqlite_dir(url)
        connect_args["check_same_thread"] = False
    engine = create_engine(url, connect_args=connect_args, future=True, hide_parameters=True)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


class Database:
    def __init__(self, url: str) -> None:
        self.url = url
        self.engine = build_engine(url)
        self.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False
        )

    def create_all(self) -> None:
        from . import models  # noqa: F401  ensure models are registered

        Base.metadata.create_all(self.engine)
        self._add_missing_columns()

    def _add_missing_columns(self) -> None:
        # create_all does not add columns to existing tables.
        if not self.url.startswith("sqlite"):
            return
        with self.engine.begin() as conn:
            user_columns = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")
            }
            if user_columns and "session_version" not in user_columns:
                conn.exec_driver_sql(
                    "ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0"
                )
            columns = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(api_tokens)")
            }
            if columns and "secret_encrypted" not in columns:
                conn.exec_driver_sql(
                    "ALTER TABLE api_tokens ADD COLUMN secret_encrypted VARCHAR(2048)"
                )
            run_columns = {
                row[1] for row in conn.exec_driver_sql("PRAGMA table_info(test_runs)")
            }
            if run_columns and "product_version" not in run_columns:
                conn.exec_driver_sql(
                    "ALTER TABLE test_runs ADD COLUMN product_version VARCHAR(128)"
                )
            if run_columns:
                conn.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_test_runs_project_product_version "
                    "ON test_runs (project_id, product_version)"
                )

    def dispose(self) -> None:
        self.engine.dispose()
