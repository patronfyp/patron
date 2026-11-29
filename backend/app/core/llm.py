"""Talking to a large language model behind one interface (ADR 0027): the AI
service calls `LLMClient.complete()` and never knows which provider answers.

Only the AI service (`app/modules/ai`) uses this. It owns the prompts, the
cache, the limits and the JSON checks; this file only moves text.
"""

import logging
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(Exception):
    """No answer: no key set, provider unreachable, timed out, or refused."""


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
            "max_tokens": 1500,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.post(
                    self._URL, headers={"Authorization": f"Bearer {self._api_key}"}, json=payload
                )
        except httpx.HTTPError as exc:
            logger.error("Could not reach Groq: %s", type(exc).__name__)
            raise LLMUnavailableError("Groq unreachable") from exc

        if response.is_error:
            # Groq's message names the cause (rate limit, bad model); never log our prompt.
            logger.error(
                "Groq refused a request (%s): %s", response.status_code, response.text[:500]
            )
            raise LLMUnavailableError(f"Groq returned {response.status_code}")

        try:
            return response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.error("Groq answered in an unexpected shape")
            raise LLMUnavailableError("Unexpected Groq response") from exc


def get_llm_client() -> LLMClient:
    """FastAPI dependency: the configured model. Tests override it."""
    settings = get_settings()
    if not settings.groq_api_key:
        return UnconfiguredLLM()
    return GroqClient(settings.groq_api_key, settings.groq_model, settings.ai_timeout_seconds)
