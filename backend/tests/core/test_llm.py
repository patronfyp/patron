"""Tests for the Groq client and the no-key fallback (#140, ADR 0027)."""

import json
import logging

import httpx
import pytest

from app.core.llm import (
    GroqClient,
    LLMBusyError,
    LLMUnavailableError,
    UnconfiguredLLM,
    get_llm_client,
)

API_KEY = "gsk_test_key_never_logged"


def _client(handler, model: str = "test-model") -> GroqClient:
    return GroqClient(API_KEY, model, 5.0, transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record how long a retry would wait, without waiting."""
    seen: list[float] = []

    async def no_sleep(seconds: float) -> None:
        seen.append(seconds)

    monkeypatch.setattr("app.core.llm.asyncio.sleep", no_sleep)
    return seen


def _in_turn(*responses: httpx.Response):
    """A fake Groq giving these responses one per request, and the call count."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return responses[len(calls) - 1]

    return handler, calls


def _answer(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


async def test_groq_gets_the_prompts_model_and_key_and_asks_for_json() -> None:
    seen: list[httpx.Request] = []

    def accept(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _answer('{"ok": true}')

    answer = await _client(accept).complete("You are helpful.", "Describe the job.")

    request = seen[0]
    payload = json.loads(request.content)
    assert answer == '{"ok": true}'
    assert request.url == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert payload["model"] == "test-model"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"] == [
        {"role": "system", "content": "You are helpful."},
        {"role": "user", "content": "Describe the job."},
    ]


async def test_a_refusal_is_unavailable_and_never_logs_the_key_or_prompt(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def refuse(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "Rate limit reached"}})

    with caplog.at_level(logging.ERROR), pytest.raises(LLMUnavailableError):
        await _client(refuse).complete("system", "secret candidate text")

    assert "Rate limit reached" in caplog.text
    assert API_KEY not in caplog.text
    assert "secret candidate text" not in caplog.text


async def test_a_timeout_is_unavailable_not_a_crash() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(LLMUnavailableError):
        await _client(slow).complete("system", "user")


async def test_an_odd_shaped_answer_is_unavailable() -> None:
    def odd(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": []})

    with pytest.raises(LLMUnavailableError):
        await _client(odd).complete("system", "user")


@pytest.mark.parametrize(
    ("model", "effort"), [("openai/gpt-oss-120b", "low"), ("llama-3.3-70b-versatile", None)]
)
async def test_only_gpt_oss_is_told_how_hard_to_think(model: str, effort: str | None) -> None:
    handler, calls = _in_turn(_answer("{}"))

    await _client(handler, model).complete("system", "user")

    payload = json.loads(calls[0].content)
    assert payload.get("reasoning_effort") == effort
    assert payload["max_completion_tokens"] == 3000


@pytest.mark.parametrize(
    ("refusal", "wait"),
    [
        (httpx.Response(429, headers={"retry-after": "2"}), 2.0),
        (httpx.Response(503), 1.0),
        (httpx.Response(400, json={"error": {"code": "json_validate_failed"}}), 0.0),
    ],
)
async def test_a_passing_problem_is_tried_once_more(
    refusal: httpx.Response, wait: float, waits: list[float]
) -> None:
    handler, calls = _in_turn(refusal, _answer('{"ok": true}'))

    answer = await _client(handler).complete("system", "user")

    assert answer == '{"ok": true}'
    assert len(calls) == 2
    assert waits == [wait]


@pytest.mark.parametrize(
    "refusal",
    [
        httpx.Response(429, headers={"retry-after": "600"}),
        httpx.Response(401, json={"error": {"message": "Invalid API Key"}}),
    ],
)
async def test_a_lasting_problem_is_not_tried_again(refusal: httpx.Response) -> None:
    handler, calls = _in_turn(refusal)

    with pytest.raises(LLMUnavailableError):
        await _client(handler).complete("system", "user")

    assert len(calls) == 1


async def test_a_cut_off_answer_is_unavailable(caplog: pytest.LogCaptureFixture) -> None:
    cut = httpx.Response(
        200, json={"choices": [{"finish_reason": "length", "message": {"content": '{"a'}}]}
    )
    handler, _calls = _in_turn(cut)

    with caplog.at_level(logging.ERROR), pytest.raises(LLMUnavailableError):
        await _client(handler).complete("system", "user")

    assert "ran out of tokens" in caplog.text


async def test_a_refusal_never_logs_the_half_written_answer(
    caplog: pytest.LogCaptureFixture,
) -> None:
    failed = httpx.Response(
        400,
        json={
            "error": {
                "code": "json_validate_failed",
                "message": "Failed to generate JSON",
                "failed_generation": "text from a candidate's CV",
            }
        },
    )
    handler, calls = _in_turn(failed, failed)

    with caplog.at_level(logging.DEBUG), pytest.raises(LLMUnavailableError):
        await _client(handler).complete("system", "user")

    assert len(calls) == 2
    assert "Failed to generate JSON" in caplog.text
    assert "text from a candidate's CV" not in caplog.text


async def test_no_key_means_unavailable_but_the_app_still_starts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.core.llm.get_settings", lambda: _Settings(groq_api_key=""))

    client = get_llm_client()

    assert isinstance(client, UnconfiguredLLM)
    assert client.available is False
    with pytest.raises(LLMUnavailableError):
        await client.complete("system", "user")


def test_a_key_means_groq_with_the_configured_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.llm.get_settings", lambda: _Settings(groq_api_key=API_KEY))

    client = get_llm_client()

    assert isinstance(client, GroqClient)
    assert client.available is True
    assert client.model == "configured-model"


class _Settings:
    """Just the fields get_llm_client reads."""

    def __init__(self, groq_api_key: str) -> None:
        self.groq_api_key = groq_api_key
        self.groq_model = "configured-model"
        self.ai_timeout_seconds = 5.0


async def test_a_per_minute_limit_is_reported_as_busy(waits: list[float]) -> None:
    refusal = httpx.Response(429, headers={"retry-after": "12"})
    handler, calls = _in_turn(refusal, refusal)

    with pytest.raises(LLMBusyError):
        await _client(handler).complete("system", "user")

    # Waited it out once before giving up.
    assert waits == [12.0]
    assert len(calls) == 2
