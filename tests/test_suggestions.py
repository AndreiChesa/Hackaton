import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import llm
from app.suggestions import SuggestionsResponse

KEY = {"X-API-Key": "test-key"}
BODY = {"interests": ["gym", "reading", "guitar"], "available_minutes": 20}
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


def with_first(**changes):
    return [dict(SAMPLE_SUGGESTIONS[0], **changes), *SAMPLE_SUGGESTIONS[1:]]


# The banned words are English words the old Romanian list let through, so a stale list fails here.
FAILURES = {
    "timeout": TimeoutError("timed out"),
    "quota or server error": RuntimeError("429 RESOURCE_EXHAUSTED"),
    "invalid json": "not json",
    "two suggestions": model_answer(SAMPLE_SUGGESTIONS[:2]),
    "duration over available": model_answer(with_first(duration_minutes=25)),
    "addiction": model_answer(with_first(description="Beat your phone addiction with a short walk.")),
    "health": model_answer(with_first(description="A short walk is good for your health.")),
    "rewards": model_answer(with_first(title="Read 10 pages and earn rewards")),
    "points": model_answer(with_first(title="Earn points by reading 10 pages")),
    "withdrawal": model_answer(with_first(description="Stretching helps with screen withdrawal.")),
    "streak": model_answer(with_first(title="Read 10 pages to keep your streak")),
}


@pytest.mark.parametrize("available_minutes", [5, 20])
@pytest.mark.parametrize("reply", FAILURES.values(), ids=FAILURES.keys())
def test_model_failures_return_the_fallback(client, gemini, reply, available_minutes):
    gemini(reply)
    assert_fallback(post(client, {**BODY, "available_minutes": available_minutes}), available_minutes)


def test_plain_english_suggestion_passes_the_word_check(client, gemini):
    gemini(model_answer(with_first(title="Take a short walk", description="A rewarding way to clear your head.")))
    assert post(client).json()["source"] == "ai"


def test_approved_weekly_review_text_passes_the_word_check():
    # #6 reuses the check; its approved sample says "a starting point", which must stay allowed.
    weekly = (SAMPLE.parent / "weekly-review.json").read_text(encoding="utf-8")
    assert llm.FORBIDDEN_WORDS.search(weekly) is None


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
    {"interests": ["reading"] * 11, "available_minutes": 20},
    {"interests": ["x" * 41], "available_minutes": 20},
    {"interests": ["   "], "available_minutes": 20},
    {"interests": ["reading"], "available_minutes": 4},
    {"interests": ["reading"], "available_minutes": 121},
    {"interests": ["reading"]},
])
def test_request_limits(client, body):
    assert post(client, body).status_code == 422


@pytest.mark.parametrize("body", [
    {"interests": ["x" * 40] * 10, "available_minutes": 5},
    {"interests": ["reading"], "available_minutes": 120},
])
def test_request_limits_accept_the_edges(client, body):
    assert post(client, body).status_code == 200


def test_requires_api_key(client):
    assert client.post("/api/suggestions", json=BODY).status_code == 401
    assert client.post("/api/suggestions", headers={"X-API-Key": "wrong"}, json=BODY).status_code == 401


def test_sample_loads_through_the_response_model():
    assert SuggestionsResponse.model_validate_json(SAMPLE.read_text(encoding="utf-8")).source == "ai"
