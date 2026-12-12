"""Tests for POST /profile/me/cv/review (#149): AI feedback on the candidate's
own uploaded CV, and skills it suggests adding to their profile."""

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.core.pdf import render_pdf
from app.core.rate_limit import CV_REVIEWS_PER_USER, RateLimiter
from app.main import app
from app.modules.profiles.service import _without_noise
from tests.fakes import FakeLLM, MemoryStorage

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
PROFILE_URL = "/api/v1/profile/me"
CV_URL = "/api/v1/profile/me/cv"
REVIEW_URL = "/api/v1/profile/me/cv/review"

_PASSWORD = "secret123"

REVIEW = {
    "weak_sections": ["No professional summary"],
    "missing_keywords": ["Docker"],
    "formatting_issues": ["Dates aren't consistent"],
    "suggested_skills": ["Python", "React"],
}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def _sign_in(client: AsyncClient, email: str = "review@example.com") -> dict:
    await client.post(
        REGISTER_URL,
        json={"email": email, "password": _PASSWORD, "full_name": "Sana Khan", "role": "candidate"},
    )
    login = await client.post(LOGIN_URL, json={"email": email, "password": _PASSWORD})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _pdf(text: str) -> bytes:
    return render_pdf(f"<html><body>{text}</body></html>")


async def _upload_cv(client: AsyncClient, headers: dict, text: str, name: str = "cv.pdf") -> None:
    pdf = _pdf(text)
    response = await client.put(
        CV_URL, headers=headers, files={"file": (name, pdf, "application/pdf")}
    )
    assert response.status_code == 200


async def test_reviews_the_uploaded_cv(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, llm: FakeLLM
) -> None:
    headers = await _sign_in(client)
    await _upload_cv(client, headers, "Experienced Python developer. Built APIs with Django.")
    llm.reply(REVIEW)

    response = await client.post(REVIEW_URL, headers=headers)

    assert response.status_code == 200
    body = response.json()
    # The score is ours, from fixed rules, and adds up to what it lists.
    assert body["ats_score"] == sum(check["points"] for check in body["ats_checks"])
    assert sum(check["max_points"] for check in body["ats_checks"]) == 100
    assert body["weak_sections"] == ["No professional summary"]
    assert sorted(body["suggested_skills"]) == ["Python", "React"]
    # The CV's own text reached the model, but never the candidate's name.
    assert "Sana Khan" not in llm.calls[0]["user"]
    assert "Python developer" in llm.calls[0]["user"]


async def test_does_not_suggest_a_skill_already_on_the_profile(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, llm: FakeLLM
) -> None:
    headers = await _sign_in(client)
    await client.patch(PROFILE_URL, headers=headers, json={"skills": ["Python"]})
    await _upload_cv(client, headers, "Python developer.")
    llm.reply(REVIEW)

    response = await client.post(REVIEW_URL, headers=headers)

    assert response.json()["suggested_skills"] == ["React"]


async def test_redacts_the_email_and_phone_before_asking(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, llm: FakeLLM
) -> None:
    headers = await _sign_in(client)
    await _upload_cv(
        client, headers, "Contact me at review@example.com or +92 300 1234567 for references."
    )
    llm.reply(REVIEW)

    await client.post(REVIEW_URL, headers=headers)

    sent = llm.calls[0]["user"]
    assert "review@example.com" not in sent
    assert "1234567" not in sent


async def test_keeps_dates_but_not_the_name_however_the_cv_writes_it(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, llm: FakeLLM
) -> None:
    headers = await _sign_in(client)
    await _upload_cv(
        client,
        headers,
        "<p>SANA</p><p>KHAN</p><p>github.com/sanakhan</p><p>Ph: 0300-1234567</p>"
        "<p>Engineer 2019 - 2023, BS 2015-2019</p>",
    )
    llm.reply(REVIEW)

    await client.post(REVIEW_URL, headers=headers)

    sent = llm.calls[0]["user"].lower()
    assert "sana" not in sent
    assert "khan" not in sent
    assert "1234567" not in sent
    # Years are not phone numbers: without them the feedback would be wrong.
    assert "2019 - 2023" in sent
    assert "2015-2019" in sent


async def test_reviews_are_rate_limited(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, limiter: RateLimiter
) -> None:
    headers = await _sign_in(client)
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()["id"]
    for _ in range(CV_REVIEWS_PER_USER.max_attempts):
        await limiter.hit(CV_REVIEWS_PER_USER, me)

    response = await client.post(REVIEW_URL, headers=headers)

    assert response.status_code == 429


async def test_needs_a_cv(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage
) -> None:
    headers = await _sign_in(client)

    response = await client.post(REVIEW_URL, headers=headers)

    assert response.status_code == 404


async def test_rejects_a_docx_cv(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage
) -> None:
    headers = await _sign_in(client)
    await client.put(
        CV_URL, headers=headers, files={"file": ("cv.docx", b"PK\x03\x04" + b"rest", "")}
    )

    response = await client.post(REVIEW_URL, headers=headers)

    assert response.status_code == 422


async def test_a_friendly_message_when_ai_is_unavailable(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage
) -> None:
    headers = await _sign_in(client)
    await _upload_cv(client, headers, "Python developer.")
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.post(REVIEW_URL, headers=headers)
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 503


async def test_the_same_cv_is_answered_from_the_cache(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, llm: FakeLLM
) -> None:
    headers = await _sign_in(client)
    await _upload_cv(client, headers, "Python developer.")
    llm.reply(REVIEW)

    first = await client.post(REVIEW_URL, headers=headers)
    second = await client.post(REVIEW_URL, headers=headers)

    assert first.json()["ats_score"] == second.json()["ats_score"]
    assert len(llm.calls) == 1


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(REVIEW_URL)

    assert response.status_code == 401


def test_noise_from_reading_the_pdf_is_not_reported_as_the_persons_mistake() -> None:
    reported = [
        "Extra symbols like ✓ appear in education line",
        "Inconsistent spacing around dashes",
        "Long paragraph in summary without line breaks",
        "Mixed bullet styles",
        "Mixed date styles: 'Jun 2025' and '2026'",
        "Experience bullets do not say what changed",
    ]

    assert _without_noise(reported) == reported[-2:]
