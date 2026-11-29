"""Tests for `GET /ai/status` (#140)."""

from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.main import app
from tests.companies.helpers import sign_up
from tests.fakes import FakeLLM, RecordingSender

STATUS_URL = "/api/v1/ai/status"


async def test_available_when_a_model_is_configured(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    me = await sign_up(client, "ali@example.com", role="candidate")

    response = await client.get(STATUS_URL, headers=me)

    assert response.status_code == 200
    assert response.json() == {"available": True}


async def test_unavailable_without_a_key(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    me = await sign_up(client, "ali@example.com", role="candidate")
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.get(STATUS_URL, headers=me)
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.json() == {"available": False}


async def test_status_needs_a_signed_in_user(client: AsyncClient) -> None:
    response = await client.get(STATUS_URL)

    assert response.status_code == 401
