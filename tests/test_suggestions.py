import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import llm
from app.suggestions import SuggestionsResponse

KEY = {"X-API-Key": "test-key"}
BODY = {"interests": ["sală", "citit", "chitară"], "available_minutes": 20}
SAMPLE = Path(__file__).parent.parent / "docs" / "samples" / "suggestions.json"
SAMPLE_SUGGESTIONS = json.loads(SAMPLE.read_text(encoding="utf-8"))["suggestions"]


class FakeModels:
    """Stands in for client.models: returns `reply` as the answer text, or raises it."""

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(text=self.reply)


@pytest.fixture
def gemini(monkeypatch):
    def install(reply):
        models = FakeModels(reply)
        monkeypatch.setattr(llm, "_client", SimpleNamespace(models=models))
        return models

    return install


def model_answer(suggestions=SAMPLE_SUGGESTIONS):
    return json.dumps({"suggestions": suggestions}, ensure_ascii=False)


def post(client, body=BODY):
    return client.post("/api/suggestions", headers=KEY, json=body)


def assert_fallback(response, available_minutes):
    body = response.json()
    assert response.status_code == 200
    assert body["source"] == "fallback"
    assert len(body["suggestions"]) == 3
    assert all(5 <= s["duration_minutes"] <= available_minutes for s in body["suggestions"])


def test_valid_model_answer_is_returned(client, gemini):
    models = gemini(model_answer())
    response = post(client)
    assert response.status_code == 200
    assert response.json() == {"suggestions": SAMPLE_SUGGESTIONS, "source": "ai"}
    sent = models.calls[0]
    assert json.loads(sent["contents"]) == BODY  # the interests reach the model as data, not as instructions
    assert sent["config"].system_instruction == (llm.PROMPTS / "suggestions.txt").read_text(encoding="utf-8")


TOO_LONG = [dict(SAMPLE_SUGGESTIONS[0], duration_minutes=25), *SAMPLE_SUGGESTIONS[1:]]
FORBIDDEN = [dict(SAMPLE_SUGGESTIONS[0], description="Un mic detox de la ecrane, doar pentru tine."), *SAMPLE_SUGGESTIONS[1:]]
POINTS = [dict(SAMPLE_SUGGESTIONS[0], title="Câștigă puncte citind 10 pagini"), *SAMPLE_SUGGESTIONS[1:]]
ADDICTION = [dict(SAMPLE_SUGGESTIONS[0], description="Te ajută să scapi de dependență."), *SAMPLE_SUGGESTIONS[1:]]
FAILURES = {
    "timeout": TimeoutError("timed out"),
    "quota or server error": RuntimeError("429 RESOURCE_EXHAUSTED"),
    "invalid json": "not json",
    "two suggestions": model_answer(SAMPLE_SUGGESTIONS[:2]),
    "duration over available": model_answer(TOO_LONG),
    "forbidden word": model_answer(FORBIDDEN),
    "points": model_answer(POINTS),
    "forbidden word with diacritics": model_answer(ADDICTION),
}


@pytest.mark.parametrize("available_minutes", [5, 20])
@pytest.mark.parametrize("reply", FAILURES.values(), ids=FAILURES.keys())
def test_model_failures_return_the_fallback(client, gemini, reply, available_minutes):
    gemini(reply)
    assert_fallback(post(client, {**BODY, "available_minutes": available_minutes}), available_minutes)


@pytest.mark.parametrize("available_minutes", [5, 20, 120])
def test_no_key_returns_the_fallback(client, available_minutes):
    assert llm._client is None  # tests run without LLM_API_KEY
    assert_fallback(post(client, {**BODY, "available_minutes": available_minutes}), available_minutes)


def test_rate_limit_returns_the_fallback_without_calling_the_model(client, gemini, monkeypatch):
    monkeypatch.setattr(llm, "AI_CALLS_PER_MINUTE", 1)
    models = gemini(model_answer())
    assert post(client).json()["source"] == "ai"
    assert_fallback(post(client), BODY["available_minutes"])
    assert len(models.calls) == 1


@pytest.mark.parametrize("body", [
    {"interests": [], "available_minutes": 20},
    {"interests": ["citit"] * 11, "available_minutes": 20},
    {"interests": ["x" * 41], "available_minutes": 20},
    {"interests": ["   "], "available_minutes": 20},
    {"interests": ["citit"], "available_minutes": 4},
    {"interests": ["citit"], "available_minutes": 121},
    {"interests": ["citit"]},
])
def test_request_limits(client, body):
    assert post(client, body).status_code == 422


@pytest.mark.parametrize("body", [
    {"interests": ["x" * 40] * 10, "available_minutes": 5},
    {"interests": ["citit"], "available_minutes": 120},
])
def test_request_limits_accept_the_edges(client, body):
    assert post(client, body).status_code == 200


def test_requires_api_key(client):
    assert client.post("/api/suggestions", json=BODY).status_code == 401


def test_sample_loads_through_the_response_model():
    assert SuggestionsResponse.model_validate_json(SAMPLE.read_text(encoding="utf-8")).source == "ai"
