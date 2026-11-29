"""Test doubles shared across test folders."""

import json
import re
from typing import Any

from app.core.email import EmailDeliveryError
from app.core.llm import LLMUnavailableError


class RecordingSender:
    """Stands in for the real email sender and keeps every email it was given."""

    def __init__(self) -> None:
        self.sent: list[dict[str, str | None]] = []
        # Set to make the next send behave like the provider refusing it.
        self.fail_next = False

    async def send(self, to: str, subject: str, body: str, html: str | None = None) -> None:
        if self.fail_next:
            self.fail_next = False
            raise EmailDeliveryError("provider refused")
        self.sent.append({"to": to, "subject": subject, "body": body, "html": html})

    def last_code(self) -> str:
        return re.search(r"\b\d{6}\b", self.sent[-1]["body"]).group()

    def last_token(self) -> str:
        """The token in the last password-reset link."""
        return re.search(r"reset-password\?token=(\S+)", self.sent[-1]["body"]).group(1)


class FakeLLM:
    """Stands in for Groq: answers from a queue and keeps every prompt it got.

    Queue a dict (sent as JSON) or a raw string (to test a bad answer); with an
    empty queue it answers `{}`. `fail_next` makes the next call unavailable.
    """

    model = "fake-model"
    available = True

    def __init__(self) -> None:
        self.replies: list[dict[str, Any] | str] = []
        self.calls: list[dict[str, str]] = []
        self.fail_next = False

    def reply(self, *answers: dict[str, Any] | str) -> None:
        self.replies.extend(answers)

    async def complete(self, system: str, user: str) -> str:
        self.calls.append({"system": system, "user": user})
        if self.fail_next:
            self.fail_next = False
            raise LLMUnavailableError("fake provider down")
        answer = self.replies.pop(0) if self.replies else {}
        return answer if isinstance(answer, str) else json.dumps(answer)


class MemoryStorage:
    """In-memory FileStorage, so tests never write to disk. `files` maps key -> bytes."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def save(self, key: str, data: bytes) -> None:
        self.files[key] = data

    async def read(self, key: str) -> bytes | None:
        return self.files.get(key)

    async def delete(self, key: str) -> None:
        self.files.pop(key, None)
