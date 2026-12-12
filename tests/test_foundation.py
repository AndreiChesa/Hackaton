from fastapi.routing import APIRoute

from app import storage as storage_module
from app.config import load_settings
from app.storage import SqliteStorage
from main import app

KEY = {"X-API-Key": "test-key"}


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_api_key_check(client):
    assert client.get("/api/ping").status_code == 401
    assert client.get("/api/ping", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/ping", headers={"X-API-Key": "\xe9".encode("latin-1")}).status_code == 401
    assert client.get("/api/ping", headers=KEY).json()["status"] == "authenticated"


def test_every_api_route_requires_key(client):
    # Guards future phases: a router added outside the protected /api router fails here.
    api_routes = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api")]
    assert api_routes
    for route in api_routes:
        for method in route.methods:
            assert client.request(method, route.path).status_code == 401, route.path


def test_config_defaults_served(client):
    body = client.get("/api/config", headers=KEY).json()
    assert body["daily_pool_size"] == 8
    assert body["offered_task_count"] == 3
    assert body["required_tasks_per_day"] == 1
    assert body["max_tasks_per_day"] == 3  # defaults to offered_task_count


def test_config_env_overrides(monkeypatch):
    monkeypatch.setenv("DAILY_POOL_SIZE", "5")
    monkeypatch.setenv("MAX_TASKS_PER_DAY", "2")
    monkeypatch.setenv("RISK_APP_CATEGORIES", '["social"]')
    monkeypatch.setenv("MAX_SPEED_KMH_RUN", "18.5")
    s = load_settings()
    assert (s.daily_pool_size, s.max_tasks_per_day, s.max_speed_kmh_run) == (5, 2, 18.5)
    assert s.risk_app_categories == ["social"]


def test_daily_cap_follows_offer_size_unless_set(monkeypatch):
    monkeypatch.setenv("OFFERED_TASK_COUNT", "4")
    assert load_settings().max_tasks_per_day == 4
    monkeypatch.setenv("MAX_TASKS_PER_DAY", "null")
    assert load_settings().max_tasks_per_day is None


def count_tables(db: SqliteStorage) -> int:
    with db.connect() as conn:
        return conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]


def test_storage_init_is_idempotent_and_drops_tables_on_version_change(tmp_path, monkeypatch):
    db = SqliteStorage(str(tmp_path / "sub" / "x.db"))
    db.init()
    with db.connect() as conn:
        conn.execute("CREATE TABLE users (id TEXT)")  # like a phase 1 table on Azure
    db.init()  # same version: tables kept
    assert count_tables(db) == 1

    new_version = storage_module.SCHEMA_VERSION + 1
    monkeypatch.setattr(storage_module, "SCHEMA_VERSION", new_version)
    db.init()  # new version: old tables dropped
    assert count_tables(db) == 0
    with db.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == new_version

