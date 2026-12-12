"""Gemini calls shared by the AI endpoints. Any failure returns None, so the route answers with its template."""

import json
import logging
import re
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.config import AI_CALLS_PER_MINUTE, LLM_API_KEY, LLM_MODEL, LLM_TIMEOUT_SECONDS

PROMPTS = Path(__file__).parent / "prompts"

# Word starts the prompts forbid: addiction or detox, health advice and diagnosis, points, rewards and
# streaks. "points" only in the plural and rewards or streaks only as whole words, so "a starting
# point" and "rewarding" stay allowed.
FORBIDDEN_WORDS = re.compile(
    r"\b(addict|detox|withdraw|toxic|diagnos|therap|treatment|medic|symptom|disorder|depress|anxi|health"
    r"|diet|calori|points\b|rewards?\b|prize|streaks?\b)",
    re.IGNORECASE,
)

log = logging.getLogger(__name__)

_client = (
    genai.Client(api_key=LLM_API_KEY, http_options=types.HttpOptions(timeout=LLM_TIMEOUT_SECONDS * 1000))
    if LLM_API_KEY
    else None
)

# shortcut: the limit is counted in this process only. Fine for the single uvicorn process on Azure;
# move it to a shared store if the backend ever runs more than one process.
_recent_calls: deque[float] = deque()
_lock = threading.Lock()
# Runs each Gemini call so the caller can stop waiting after LLM_TIMEOUT_SECONDS. Sized to the limit
# above, so a call almost never waits for a worker; if it does, the deadline still counts.
_pool = ThreadPoolExecutor(max_workers=AI_CALLS_PER_MINUTE)


def _take_call() -> bool:
    """Records a Gemini call if it fits in the per-minute limit."""
    now = time.monotonic()
    with _lock:
        while _recent_calls and now - _recent_calls[0] >= 60:
            _recent_calls.popleft()
        if len(_recent_calls) >= AI_CALLS_PER_MINUTE:
            return False
        _recent_calls.append(now)
        return True


def _generate(prompt_file: str, data: dict, schema: type[BaseModel]) -> str:
    response = _client.models.generate_content(
        model=LLM_MODEL,
        # User text goes in as JSON data; the instructions live only in the prompt file.
        contents=json.dumps(data, ensure_ascii=False),
        config=types.GenerateContentConfig(
            system_instruction=(PROMPTS / prompt_file).read_text(encoding="utf-8"),
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            automatic_continuation=False,  # one request per call
        ),
    )
    return response.text


def ask_gemini(prompt_file: str, data: dict, schema: type[BaseModel]) -> BaseModel | None:
    """The model's answer to `data`, checked against `schema` and the wording rules, or None."""
    if _client is None:
        return None
    if not _take_call():
        log.warning("AI call limit reached, answering with the template")
        return None
    try:
        # The SDK timeout applies to each network step, so one call could take 20 to 30 s; this caps the
        # whole call. A call that runs over finishes in the pool, and its answer is dropped.
        text = _pool.submit(_generate, prompt_file, data, schema).result(timeout=LLM_TIMEOUT_SECONDS)
        answer = schema.model_validate_json(text)
    except Exception as error:  # timeout, 429/5xx, invalid JSON, a broken limit: all mean "use the template"
        # Only the error type: messages can echo the request, and user text and keys stay out of the logs.
        log.warning("Gemini call failed: %s", type(error).__name__)
        return None
    if FORBIDDEN_WORDS.search(json.dumps(answer.model_dump(), ensure_ascii=False)):
        log.warning("Gemini answer broke a wording rule, answering with the template")
        return None
    return answer
