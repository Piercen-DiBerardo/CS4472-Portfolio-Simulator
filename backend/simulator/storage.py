"""Transactional durable state. SQLite locally; PostgreSQL for shared cloud replicas."""
from pathlib import Path
from contextlib import contextmanager
import os
import threading
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.pool import StaticPool


class Database:
    def __init__(self, url):
        self.lock = threading.RLock()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        options = {"pool_pre_ping": True, "hide_parameters": True}
        if url.startswith("sqlite:"):
            options["connect_args"] = {"timeout": 30, "check_same_thread": False}
            if url in ("sqlite://", "sqlite:///:memory:"):
                options["poolclass"] = StaticPool
        self.engine = create_engine(url, **options)
        self.dialect = self.engine.dialect.name
        if self.dialect not in ("sqlite", "postgresql"):
            self.engine.dispose()
            raise ValueError("State storage supports SQLite or PostgreSQL only.")
        if self.dialect == "sqlite":
            @event.listens_for(self.engine, "connect")
            def configure(connection, _):
                connection.execute("PRAGMA busy_timeout=30000")
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA synchronous=FULL")
            filename = self.engine.url.database
            if filename and filename != ":memory:":
                path = Path(filename)
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                descriptor = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
                os.close(descriptor)
                path.chmod(0o600)

    def upsert(self, table, values, keys, updates):
        insert = sqlite_insert if self.dialect == "sqlite" else postgres_insert
        statement = insert(table).values(**values)
        return statement.on_conflict_do_update(index_elements=keys, set_=updates)

    def ping(self):
        with self.transaction() as connection:
            connection.execute(text("SELECT 1"))
        return True

    def create_tables(self, metadata):
        with self.transaction(write=True) as connection:
            if self.dialect == "postgresql":
                connection.execute(text("SELECT pg_advisory_xact_lock(447101)"))
            metadata.create_all(connection)

    @contextmanager
    def transaction(self, write=False):
        # Also protects the single SQLite connection used by isolated memory tests.
        with self.lock, self.engine.connect() as connection:
            if write and self.dialect == "sqlite":
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                connection.begin()
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def close(self):
        self.engine.dispose()
