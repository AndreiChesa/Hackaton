import os
import tempfile

import pytest
from fastapi.testclient import TestClient

# Set before main/app are imported; load_dotenv never overrides these, so a local .env is ignored.
os.environ["API_KEY"] = "test-key"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from main import app  # noqa: E402


@pytest.fixture
def client():
    if os.path.exists(os.environ["DB_PATH"]):
        os.remove(os.environ["DB_PATH"])  # fresh database per test
    with TestClient(app) as c:  # the with-block runs the lifespan (storage init)
        yield c
