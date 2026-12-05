"""Tests for a CV's PDF (#169, ADR 0030 decisions 8-10)."""

import io

import pytest
from httpx import AsyncClient
from pypdf import PdfReader

from app.core import pdf as pdf_module
from app.core.rate_limit import RateLimiter
from app.modules.cvs.pdf import cv_html
from app.modules.cvs.schemas import CvRead
from tests.connections.helpers import user, verify
from tests.endorsements.helpers import GOOD_TEXT, URL, ask, setup
from tests.fakes import RecordingSender

CVS = "/api/v1/cvs"
LUMS = "Lahore University of Management Sciences (LUMS)"

ENTRY = {
    "title": "Software Engineer",
    "organisation": "Garner",
    "location": "Lahore",
    "start": "2023-03",
    "current": True,
    "bullets": ["Built the payments API", "Ran on-call for two years"],
}
FULL = {
    "basics": {
        "full_name": "Ali Khan",
        "headline": "Backend developer",
        "city": "Lahore",
        "email": "ali@example.com",
        "phone": "+923001234567",
        "links": ["github.com/ali"],
    },
    "summary": "I build reliable APIs.",
    "experience": [ENTRY],
    "education": [{"title": "BSc Computer Science", "organisation": LUMS, "end": "2023"}],
    "skills": ["Python", "FastAPI"],
    "projects": [{"title": "Patron", "bullets": ["A hiring platform"]}],
    "certifications": [{"title": "AWS Developer", "organisation": "Amazon", "end": "2024-06"}],
    "languages": [{"name": "English", "level": "Fluent"}],
    "custom": [{"heading": "Volunteering", "bullets": ["Taught coding to kids"]}],
}


def _text(pdf: bytes) -> str:
    """The PDF's text in lower case: some templates print headings in capitals.
    (Separators such as "·" come out of the extractor as "?", though they print.)"""
    pages = PdfReader(io.BytesIO(pdf)).pages
    return " ".join(page.extract_text() for page in pages).lower()


async def _cv(client: AsyncClient, headers: dict, data: dict, template: str = "classic") -> dict:
    cv = (
        await client.post(
            CVS,
            headers=headers,
            json={"name": "Backend CV", "template": template, "prefill": False},
        )
    ).json()
    saved = await client.put(
        f"{CVS}/{cv['id']}", headers=headers, json={"version": 1, "data": {**cv["data"], **data}}
    )
    assert saved.status_code == 200, saved.text
    return saved.json()


@pytest.mark.parametrize("template", ["classic", "modern", "compact"])
async def test_every_template_prints_every_section(
    client: AsyncClient, clean_users_table: None, template: str
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, FULL, template)

    response = await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    text = _text(response.content)
    for expected in [
        "Ali Khan",
        "Backend developer",
        "ali@example.com",
        "github.com/ali",
        "I build reliable APIs.",
        "Software Engineer",
        "Garner",
        "Mar 2023",
        "Present",
        "Built the payments API",
        "BSc Computer Science",
        "Python, FastAPI",
        "A hiring platform",
        "AWS Developer",
        "Jun 2024",
        "English (Fluent)",
        "Volunteering",
        "Taught coding to kids",
    ]:
        assert expected.lower() in text, (template, expected)
    # The dash between dates printed once as the digits "2013".
    assert "2013" not in text


async def test_the_download_is_private_and_named_after_the_cv(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, FULL)
    await client.patch(f"{CVS}/{cv['id']}", headers=ali, json={"name": 'Backend / "Data" CV'})

    response = await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)

    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-disposition"] == 'attachment; filename="Backend-Data-CV.pdf"'


async def test_hidden_sections_and_empty_ones_are_left_out(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(
        client,
        ali,
        {**FULL, "projects": [], "layout": {"order": ["summary"], "hidden": ["skills"]}},
    )

    text = _text((await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)).content)

    assert "fastapi" not in text
    assert "projects" not in text
    assert "experience" in text  # missing from the order, so added after it


async def test_the_order_of_sections_follows_the_layout(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, {**FULL, "layout": {"order": ["skills", "summary"]}})

    text = _text((await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)).content)

    assert text.index("python, fastapi") < text.index("i build reliable apis.")


async def test_user_text_is_printed_as_text_never_as_markup(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    sneaky = '<img src="http://169.254.169.254/x"><b>bold</b> & </style>'
    cv = await _cv(client, ali, {"summary": sneaky, "basics": {"full_name": "<script>x</script>"}})

    html = cv_html(CvRead.model_validate(cv))
    response = await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)

    assert "<img" not in html
    assert "<script>" not in html
    assert "&lt;img src=&quot;http://169.254.169.254/x&quot;&gt;" in html
    assert response.status_code == 200
    assert "<b>bold</b>" in _text(response.content)


def test_the_renderer_fetches_nothing_from_outside() -> None:
    asked: list[str] = []
    original = pdf_module._refuse

    def spy(uri: str, rel: str) -> str:
        asked.append(uri)
        return original(uri, rel)

    pdf_module._refuse = spy
    try:
        pdf = pdf_module.render_pdf(
            '<html><head><link rel="stylesheet" href="http://127.0.0.1:9/a.css"></head>'
            '<body><img src="http://127.0.0.1:9/i.png"><p>hello</p></body></html>'
        )
    finally:
        pdf_module._refuse = original

    assert set(asked) == {"http://127.0.0.1:9/a.css", "http://127.0.0.1:9/i.png"}
    assert "hello" in _text(pdf)


async def test_verified_marks_and_recommendations_are_printed(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    await verify(ali[1], "university", "ali@lums.edu.pk")
    rec_id = (await ask(client, ali, sara, job_id)).json()["id"]
    await client.post(f"{URL}/{rec_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT})
    cv = await _cv(client, ali[0], {**FULL, "recommendations": [rec_id]})

    text = _text((await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali[0])).content)
    await client.post(f"{URL}/{rec_id}/withdraw", headers=sara[0])
    after = _text((await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali[0])).content)

    assert "verified" in text and "lums.edu.pk" in text
    assert "recommendations" in text
    assert "sara" in text and "professional connection" in text
    assert "payments api on time" in text
    assert "payments api on time" not in after
    assert "recommendations" not in after


async def test_a_cv_past_three_pages_is_refused(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    long_entry = {**ENTRY, "bullets": ["A long line of work done " * 10] * 12}
    cv = await _cv(client, ali, {"experience": [long_entry] * 20})

    response = await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)

    assert response.status_code == 422
    assert "3 pages" in response.json()["detail"]


async def test_only_the_owner_gets_the_pdf(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    cv = await _cv(client, ali, FULL)

    other = await client.get(f"{CVS}/{cv['id']}/pdf", headers=sara)
    signed_out = await client.get(f"{CVS}/{cv['id']}/pdf")

    assert other.status_code == 404
    assert signed_out.status_code == 401


async def test_twenty_pdfs_an_hour(
    client: AsyncClient, clean_users_table: None, limiter: RateLimiter
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, {"summary": "Short"})

    statuses = [
        (await client.get(f"{CVS}/{cv['id']}/pdf", headers=ali)).status_code for _ in range(21)
    ]

    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429
