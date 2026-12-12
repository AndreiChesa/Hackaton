"""Demo data, run on every startup. Phase 5 adds the sample history."""

from app.storage import Storage

DEMO_USERS = [("alex", "Alex"), ("mama", "Mama"), ("radu", "Radu")]


def seed(storage: Storage) -> None:
    storage.ensure_users(DEMO_USERS)
