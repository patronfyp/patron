"""Tests for the Groq client and the no-key fallback (#140, ADR 0027)."""

import json
import logging

import httpx
import pytest

from app.core.llm import GroqClient, LLMUnavailableError, UnconfiguredLLM, get_llm_client

API_KEY = "gsk_test_key_never_logged"


def _client(handler) -> GroqClient:
    return GroqClient(API_KEY, "test-model", 5.0, transport=httpx.MockTransport(handler))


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
