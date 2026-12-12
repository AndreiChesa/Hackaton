import os

import pytest
from fastapi.testclient import TestClient

# Set before main/app are imported; load_dotenv never overrides it, so a local .env is ignored.
os.environ["API_KEY"] = "test-key"

from main import app  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
