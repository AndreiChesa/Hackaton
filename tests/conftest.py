import os

import pytest
from fastapi.testclient import TestClient

# Set before main/app are imported; load_dotenv never overrides these, so a local .env is ignored.
# An empty LLM_API_KEY keeps the real Gemini key out of the tests: no network, no quota.
os.environ["API_KEY"] = "test-key"
os.environ["LLM_API_KEY"] = ""

from app import llm  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def reset_rate_limit():
    llm._recent_calls.clear()
