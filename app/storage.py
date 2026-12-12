"""Storage behind a small interface so SQLite can be swapped later (open decision 3).

Each phase adds its tables to SCHEMA and bumps SCHEMA_VERSION. Rows are returned as dicts.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from app.config import DB_PATH

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id                   TEXT PRIMARY KEY,
    display_name         TEXT NOT NULL,
    milestone_days       INTEGER,
    milestone_started_on TEXT,
    mode                 TEXT NOT NULL DEFAULT 'real',
    created_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS user_interests (
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    interest_id TEXT NOT NULL,
    PRIMARY KEY (user_id, interest_id)
);
CREATE TABLE IF NOT EXISTS key_locations (
    id       INTEGER PRIMARY KEY,
    user_id  TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type     TEXT NOT NULL,
    name     TEXT NOT NULL,
    lat      REAL NOT NULL,
    lon      REAL NOT NULL,
    radius_m INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS missions (
    id                TEXT PRIMARY KEY,
    user_id           TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type              TEXT NOT NULL,
    status            TEXT NOT NULL,
    title             TEXT NOT NULL,
    description       TEXT NOT NULL,
    interest_id       TEXT,
    activity          TEXT NOT NULL,
    verification      TEXT NOT NULL,
    location_name     TEXT,
    lat               REAL,
    lon               REAL,
    radius_m          INTEGER,
    min_dwell_seconds INTEGER,
    points            INTEGER NOT NULL,
    date              TEXT,
    created_at        TEXT NOT NULL,
    completed_at      TEXT,
    completed_on      TEXT
);
"""

MISSION_COLUMNS = (
    "id", "user_id", "type", "status", "title", "description", "interest_id", "activity",
    "verification", "location_name", "lat", "lon", "radius_m", "min_dwell_seconds", "points",
    "date", "created_at",
)


class Storage(Protocol):
    def init(self) -> None: ...
    def ensure_users(self, users: list[tuple[str, str]]) -> None: ...
    def list_users(self) -> list[dict]: ...
    def get_user(self, user_id: str) -> dict | None: ...
    def save_profile(self, user_id: str, display_name: str | None, interest_ids: list[str],
                     key_locations: list[dict], milestone_days: int, today: str) -> None: ...
    def get_profile(self, user_id: str) -> dict: ...
    def add_missions(self, missions: list[dict]) -> None: ...
    def list_missions(self, user_id: str, day: str, statuses: list[str], include_coop: bool) -> list[dict]: ...
    def get_mission(self, user_id: str, mission_id: str) -> dict | None: ...
    def set_status(self, mission_id: str, from_status: str, to_status: str) -> bool: ...
    def mark_completed(self, mission_id: str, completed_at: str, completed_on: str) -> bool: ...
    def count_personal_completed(self, user_id: str, day: str) -> int: ...
    def active_days(self, user_id: str, min_completions: int) -> list[str]: ...
    def total_points(self, user_id: str) -> int: ...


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

    def _all(self, sql: str, params=()) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(sql, params)]

    def _one(self, sql: str, params=()) -> dict | None:
        rows = self._all(sql, params)
        return rows[0] if rows else None

    def _write(self, sql: str, params=()) -> int:
        with self.connect() as conn:
            return conn.execute(sql, params).rowcount

    def ensure_users(self, users):
        with self.connect() as conn:
            conn.executemany("INSERT OR IGNORE INTO users (id, display_name) VALUES (?, ?)", users)

    def list_users(self):
        return self._all("SELECT id, display_name FROM users ORDER BY rowid")

    def get_user(self, user_id):
        return self._one("SELECT * FROM users WHERE id = ?", (user_id,))

    def save_profile(self, user_id, display_name, interest_ids, key_locations, milestone_days, today):
        with self.connect() as conn:  # one transaction: the profile is replaced as a whole
            conn.execute(
                "UPDATE users SET display_name = COALESCE(?, display_name), milestone_days = ?,"
                " milestone_started_on = COALESCE(milestone_started_on, ?) WHERE id = ?",
                (display_name, milestone_days, today, user_id),
            )
            conn.execute("DELETE FROM user_interests WHERE user_id = ?", (user_id,))
            conn.executemany("INSERT INTO user_interests VALUES (?, ?)", [(user_id, i) for i in interest_ids])
            conn.execute("DELETE FROM key_locations WHERE user_id = ?", (user_id,))
            conn.executemany(
                "INSERT INTO key_locations (user_id, type, name, lat, lon, radius_m) VALUES (?, ?, ?, ?, ?, ?)",
                [(user_id, k["type"], k["name"], k["lat"], k["lon"], k["radius_m"]) for k in key_locations],
            )

    def get_profile(self, user_id):
        interests = self._all("SELECT interest_id FROM user_interests WHERE user_id = ? ORDER BY rowid", (user_id,))
        locations = self._all("SELECT * FROM key_locations WHERE user_id = ? ORDER BY id", (user_id,))
        return {"interest_ids": [r["interest_id"] for r in interests], "key_locations": locations}

    def add_missions(self, missions):
        cols = ", ".join(MISSION_COLUMNS)
        marks = ", ".join("?" for _ in MISSION_COLUMNS)
        with self.connect() as conn:
            # OR IGNORE: two concurrent first requests generate the same deterministic ids.
            conn.executemany(
                f"INSERT OR IGNORE INTO missions ({cols}) VALUES ({marks})",
                [tuple(m[c] for c in MISSION_COLUMNS) for m in missions],
            )

    def list_missions(self, user_id, day, statuses, include_coop):
        marks = ", ".join("?" for _ in statuses)
        coop = " OR type = 'coop'" if include_coop else ""
        return self._all(
            f"SELECT * FROM missions WHERE user_id = ? AND (date = ?{coop}) AND status IN ({marks}) ORDER BY id",
            (user_id, day, *statuses),
        )

    def get_mission(self, user_id, mission_id):
        return self._one("SELECT * FROM missions WHERE id = ? AND user_id = ?", (mission_id, user_id))

    def set_status(self, mission_id, from_status, to_status):
        return self._write(
            "UPDATE missions SET status = ? WHERE id = ? AND status = ?", (to_status, mission_id, from_status)
        ) == 1

    def mark_completed(self, mission_id, completed_at, completed_on):
        return self._write(
            "UPDATE missions SET status = 'completed', completed_at = ?, completed_on = ?"
            " WHERE id = ? AND status = 'active'",
            (completed_at, completed_on, mission_id),
        ) == 1

    def count_personal_completed(self, user_id, day):
        return self._one(
            "SELECT count(*) AS n FROM missions WHERE user_id = ? AND completed_on = ? AND type != 'coop'",
            (user_id, day),
        )["n"]

    def active_days(self, user_id, min_completions):
        rows = self._all(
            "SELECT completed_on FROM missions WHERE user_id = ? AND status = 'completed'"
            " GROUP BY completed_on HAVING count(*) >= ? ORDER BY completed_on",
            (user_id, min_completions),
        )
        return [r["completed_on"] for r in rows]

    def total_points(self, user_id):
        return self._one(
            "SELECT coalesce(sum(points), 0) AS n FROM missions WHERE user_id = ? AND status = 'completed'",
            (user_id,),
        )["n"]


storage: Storage = SqliteStorage(DB_PATH)
