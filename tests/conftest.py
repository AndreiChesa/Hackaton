import os
import time
from types import SimpleNamespace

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


class FakeModels:
    """Stands in for client.models: after `delay` seconds, returns `reply` as the answer text or raises it."""

    def __init__(self, reply, delay=0):
        self.reply = reply
        self.delay = delay
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        time.sleep(self.delay)
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(text=self.reply)


@pytest.fixture
def gemini(monkeypatch):
    """Installs a fake Gemini client: gemini(reply) or gemini(reply, delay=seconds)."""

    def install(reply, delay=0):
        models = FakeModels(reply, delay)
        monkeypatch.setattr(llm, "_client", SimpleNamespace(models=models))
        return models

    return install
