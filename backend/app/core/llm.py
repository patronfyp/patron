"""Talking to a large language model behind one interface (ADR 0027): the AI
service calls `LLMClient.complete()` and never knows which provider answers.

Only the AI service (`app/modules/ai`) uses this. It owns the prompts, the
cache, the limits and the JSON checks; this file only moves text.
"""

import asyncio
import logging
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# gpt-oss "thinks" before it answers, and that thinking is paid for out of the
# same token limit as the answer. Low effort and room to spare keep long answers
# whole; not more room, because the free tier allows 8K tokens a minute.
_REASONING_EFFORT = "low"
_MAX_COMPLETION_TOKENS = 3000

# The longest we keep a user waiting before trying once more.
_MAX_RETRY_WAIT = 15.0
_DEFAULT_RETRY_WAIT = 1.0


class LLMUnavailableError(Exception):
    """No answer: no key set, provider unreachable, timed out, or refused."""


class LLMBusyError(LLMUnavailableError):
    """Refused for now because of the provider's per-minute limit."""


class LLMClient(Protocol):
    """Anything that can answer a system + user prompt with one JSON object."""

    # The model's name, stored next to each cached answer.
    model: str
    # False when there is no provider; AI features then report "unavailable".
    available: bool

    async def complete(self, system: str, user: str) -> str:
        """The model's answer: a JSON object, as text. Raises LLMUnavailableError."""
        ...


class UnconfiguredLLM:
    """Stands in when GROQ_API_KEY is empty, so the app still starts."""

    model = "none"
    available = False

    async def complete(self, system: str, user: str) -> str:
        raise LLMUnavailableError("GROQ_API_KEY is not set")


class GroqClient:
    """Groq's OpenAI-compatible chat API, asked for a JSON object."""

    _URL = "https://api.groq.com/openai/v1/chat/completions"
    available = True

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._timeout = timeout
        # Tests pass a fake transport; real runs use the network.
        self._transport = transport

    async def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            # Groq checks the answer is valid JSON; our schema check comes after.
            "response_format": {"type": "json_object"},
            # Low: drafts and explanations should be steady, not creative.
            "temperature": 0.3,
            "max_completion_tokens": _MAX_COMPLETION_TOKENS,
        }
        # Other models refuse these two settings.
        if self.model.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = _REASONING_EFFORT
            payload["include_reasoning"] = False

        response = await self._post(payload)
        wait = _retry_wait(response)
        if wait is not None:
            logger.warning("Groq refused a request (%s), trying once more", response.status_code)
            await asyncio.sleep(wait)
            response = await self._post(payload)

        if response.is_error:
            # Groq's message names the cause (rate limit, bad model). Only the
            # message: the rest of the body can quote the half-written answer.
            logger.error(
                "Groq refused a request (%s): %s",
                response.status_code,
                _error(response).get("message", "no message"),
            )
            busy = response.status_code == 429
            error = LLMBusyError if busy else LLMUnavailableError
            raise error(f"Groq returned {response.status_code}")

        try:
            choice = response.json()["choices"][0]
            content = choice["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.error("Groq answered in an unexpected shape")
            raise LLMUnavailableError("Unexpected Groq response") from exc

        if choice.get("finish_reason") == "length" or not content:
            logger.error("Groq ran out of tokens before finishing its answer")
            raise LLMUnavailableError("Groq answer was cut off")
        return content

    async def _post(self, payload: dict) -> httpx.Response:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                return await client.post(
                    self._URL, headers={"Authorization": f"Bearer {self._api_key}"}, json=payload
                )
        except httpx.HTTPError as exc:
            # No second try: after a timeout the user has already waited enough.
            logger.error("Could not reach Groq: %s", type(exc).__name__)
            raise LLMUnavailableError("Groq unreachable") from exc


def _error(response: httpx.Response) -> dict:
    """The `error` object of a refusal, or {} when the body has none."""
    try:
        error = response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return {}
    return error if isinstance(error, dict) else {}


def _retry_wait(response: httpx.Response) -> float | None:
    """Seconds to wait before one more try, or None when it would not help."""
    if response.status_code == 429:
        try:
            wait = float(response.headers.get("retry-after", _DEFAULT_RETRY_WAIT))
        except ValueError:
            wait = _DEFAULT_RETRY_WAIT
        # A longer wait is a daily or heavy limit: better to say so now.
        return wait if wait <= _MAX_RETRY_WAIT else None
    if response.status_code >= 500:
        return _DEFAULT_RETRY_WAIT
    # Groq's own JSON check failed; the next answer is usually fine.
    if _error(response).get("code") == "json_validate_failed":
        return 0.0
    return None


def get_llm_client() -> LLMClient:
    """FastAPI dependency: the configured model. Tests override it."""
    settings = get_settings()
    if not settings.groq_api_key:
        return UnconfiguredLLM()
    return GroqClient(settings.groq_api_key, settings.groq_model, settings.ai_timeout_seconds)
