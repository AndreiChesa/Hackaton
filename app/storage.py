"""Storage behind a small interface so SQLite can be swapped later (open decision 3).

Each phase adds its tables to SCHEMA and bumps SCHEMA_VERSION.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from app.config import DB_PATH

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id           TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""


class Storage(Protocol):
    def init(self) -> None: ...


class SqliteStorage:
    def __init__(self, path: str):
        self.path = path

    @contextmanager
    def connect(self):
        # One short-lived connection per operation: safe across FastAPI's worker threads.
        # Default rollback journal, not WAL: WAL does not work on Azure's network-mounted /home.
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:  # commit on success, rollback on error
                yield conn
        finally:
            conn.close()

    def init(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                # shortcut: a schema change drops all tables (demo data is reseeded on startup),
                # add real migrations if non-demo data must survive deploys.
                conn.execute("PRAGMA foreign_keys = OFF")
                tables = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                for (name,) in tables:
                    conn.execute(f'DROP TABLE "{name}"')
            conn.executescript(SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


storage: Storage = SqliteStorage(DB_PATH)
