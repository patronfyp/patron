"""Tests for attaching a CV Builder CV to a recommendation request (#170,
Module 5A.4, ADR 0030 decision 10)."""

import io

from httpx import AsyncClient
from pypdf import PdfReader

from app.core.rate_limit import RateLimiter
from tests.connections.helpers import user
from tests.endorsements.helpers import CV_URL, PDF, URL, Person, ask, setup
from tests.fakes import MemoryStorage, RecordingSender

CVS = "/api/v1/cvs"


async def _cv(client: AsyncClient, person: Person, summary: str = "Backend developer") -> dict:
    cv = (
        await client.post(CVS, headers=person[0], json={"name": "Backend CV", "prefill": False})
    ).json()
    data = {**cv["data"], "summary": summary, "basics": {"full_name": "Ali Khan"}}
    return (
        await client.put(f"{CVS}/{cv['id']}", headers=person[0], json={"version": 1, "data": data})
    ).json()


def _text(pdf: bytes) -> str:
    return " ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


async def test_the_endorser_reads_the_cv_the_candidate_attached(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    cv = await _cv(client, ali, "Builds payment systems")

    request = await ask(client, ali, sara, job_id, cv_id=cv["id"])
    rec_id = request.json()["id"]
    as_sara = await client.get(f"{URL}/{rec_id}", headers=sara[0])
    download = await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])

    assert request.status_code == 201
    assert request.json()["has_builder_cv"] is True
    assert as_sara.json()["has_builder_cv"] is True
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.headers["cache-control"] == "private, no-store"
    assert "Backend-CV.pdf" in download.headers["content-disposition"]
    assert "Builds payment systems" in _text(download.content)


async def test_without_one_the_uploaded_cv_is_used_as_before(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    await client.put(CV_URL, headers=ali[0], files={"file": ("ali.pdf", PDF, "application/pdf")})

    rec_id = (await ask(client, ali, sara, job_id)).json()["id"]
    download = await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])

    assert (await client.get(f"{URL}/{rec_id}", headers=sara[0])).json()["has_builder_cv"] is False
    assert download.status_code == 200
    assert download.content == PDF


async def test_someone_elses_cv_or_an_unknown_one_is_refused(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    saras_cv = await _cv(client, sara)

    theirs = await ask(client, ali, sara, job_id, cv_id=saras_cv["id"])
    unknown = await ask(client, ali, sara, job_id, cv_id="00000000-0000-0000-0000-000000000000")

    assert theirs.status_code == 422
    assert unknown.status_code == 422
    # Nothing was created, so a correct request still goes through.
    assert (await ask(client, ali, sara, job_id)).status_code == 201


async def test_the_cv_closes_once_the_request_is_answered(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    cv = await _cv(client, ali)
    rec_id = (await ask(client, ali, sara, job_id, cv_id=cv["id"])).json()["id"]
    await client.post(f"{URL}/{rec_id}/decline", headers=sara[0], json={})

    after = await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])

    assert after.status_code == 409


async def test_only_the_endorser_reads_it(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    stranger = await user(client, "zed")
    cv = await _cv(client, ali)
    rec_id = (await ask(client, ali, sara, job_id, cv_id=cv["id"])).json()["id"]

    as_candidate = await client.get(f"{URL}/{rec_id}/cv", headers=ali[0])
    as_stranger = await client.get(f"{URL}/{rec_id}/cv", headers=stranger[0])
    the_cv_itself = await client.get(f"{CVS}/{cv['id']}/pdf", headers=sara[0])

    assert as_candidate.status_code == 404
    assert as_stranger.status_code == 404
    # The request opens this one PDF, not the CV itself.
    assert the_cv_itself.status_code == 404


async def test_a_deleted_cv_falls_back_to_the_uploaded_one(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    cv = await _cv(client, ali)
    rec_id = (await ask(client, ali, sara, job_id, cv_id=cv["id"])).json()["id"]

    await client.delete(f"{CVS}/{cv['id']}", headers=ali[0])
    no_upload = await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])
    await client.put(CV_URL, headers=ali[0], files={"file": ("ali.pdf", PDF, "application/pdf")})
    uploaded = await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])

    assert (await client.get(f"{URL}/{rec_id}", headers=sara[0])).json()["has_builder_cv"] is False
    assert no_upload.status_code == 404
    assert uploaded.content == PDF


async def test_the_endorser_reads_the_cv_as_it_is_now(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    cv = await _cv(client, ali, "First version")
    rec_id = (await ask(client, ali, sara, job_id, cv_id=cv["id"])).json()["id"]
    data = {**cv["data"], "summary": "Second version"}
    await client.put(f"{CVS}/{cv['id']}", headers=ali[0], json={"version": 2, "data": data})

    text = _text((await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])).content)

    assert "Second version" in text


async def test_the_endorser_counts_against_the_pdf_limit(
    client: AsyncClient,
    clean_users_table: None,
    sender: RecordingSender,
    limiter: RateLimiter,
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    cv = await _cv(client, ali)
    rec_id = (await ask(client, ali, sara, job_id, cv_id=cv["id"])).json()["id"]

    statuses = [
        (await client.get(f"{URL}/{rec_id}/cv", headers=sara[0])).status_code for _ in range(21)
    ]

    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429
