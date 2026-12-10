"""Downloading your own data (#224, ADR 0035)."""

import json

from httpx import AsyncClient
from sqlalchemy import select

from app.core.database import Base, SessionLocal
from app.modules.auth.models import User
from tests.connections.helpers import PASSWORD, user
from tests.endorsements.helpers import GOOD_TEXT, recommend, setup
from tests.fakes import MemoryStorage, RecordingSender
from tests.profiles.account_helpers import EXPORT_URL, PROFILE_URL, upload_everything

SARAS_TEXT = "Ali is dependable, reviews every change with care, and teaches the whole team daily."


def _keys(value) -> set[str]:
    """Every key of every object in the export, however deep."""
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys(v)}
    return set()


# Every table that holds a user's id is exported, or is named here with the reason
# it is not. A new table that is neither fails the test below: someone must decide.
EXPORTED = {
    "connection_requests": "connection_requests",
    "connections": "connections",
    "cvs": "cvs",
    "email_verifications": "verified_emails",
    "endorsements": "endorsements_written",
    "notifications": "notifications",
    "profiles": "profile",
    "saved_jobs": "saved_jobs",
    "user_identities": "account",
    "user_roles": "account",
    "verification_documents": "verification_documents",
}
NOT_EXPORTED = {
    "refresh_tokens": "sign-in credentials, not personal data",
    "password_reset_tokens": "credentials (hashes), not personal data",
    "company_members": "the company's record of its team; the person's role is in the company page",
    "companies": "the company's own record, which only names who created it",
    "company_invites": "the company's own record, which only names who invited",
    "jobs": "the company's own record, which only names who created it",
}


async def _setup_with_data(client: AsyncClient, sender: RecordingSender):
    _owner, job_id, ali, sara = await setup(client, sender)
    await client.patch(
        PROFILE_URL,
        headers=ali[0],
        json={"headline": "Backend engineer", "phone": "+923001234567"},
    )
    await client.patch(
        PROFILE_URL, headers=sara[0], json={"headline": "Sara's secret", "phone": "+923009999999"}
    )
    assert (await recommend(client, ali, sara, job_id)).status_code == 201
    mine = await recommend(client, sara, ali, job_id, text=SARAS_TEXT)
    assert mine.status_code == 201, mine.text
    return job_id, ali, sara


async def test_it_needs_a_token(client: AsyncClient) -> None:
    assert (await client.get(EXPORT_URL)).status_code == 401


async def test_it_is_a_download_that_is_not_cached(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    response = await client.get(EXPORT_URL, headers=ali)

    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith('attachment; filename="patron-data-')
    assert response.headers["cache-control"] == "no-store"


async def test_it_holds_my_own_data(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _job_id, ali, _sara = await _setup_with_data(client, sender)
    await upload_everything(client, ali[0])

    data = (await client.get(EXPORT_URL, headers=ali[0])).json()

    assert data["account"]["email"] == "ali@example.com"
    assert data["account"]["full_name"] == "Ali"
    assert data["account"]["sign_in_methods"] == ["password"]
    assert data["profile"]["headline"] == "Backend engineer"
    assert data["profile"]["phone"] == "+923001234567"
    assert [c["name"] for c in data["connections"]] == ["Sara"]
    written, received = data["endorsements_written"], data["endorsements_received"]
    assert [e["recommendation"] for e in written] == [GOOD_TEXT]
    assert [e["candidate"] for e in written] == ["Sara"]
    assert [e["endorser"] for e in received] == ["Sara"]
    assert received[0]["job"] == "Backend Engineer"
    assert [d["filename"] for d in data["verification_documents"]] == ["transcript.pdf"]
    assert data["notifications"], "Ali was told about Sara's recommendation"


async def test_it_leaves_out_secrets_and_other_peoples_details(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _job_id, ali, _sara = await _setup_with_data(client, sender)
    await upload_everything(client, ali[0])
    async with SessionLocal() as session:
        password_hash = await session.scalar(
            select(User.password).where(User.email == "ali@example.com")
        )

    text = (await client.get(EXPORT_URL, headers=ali[0])).text

    assert password_hash not in text
    assert PASSWORD not in text
    secret_keys = {
        "password",
        "token",
        "token_hash",
        "code_hash",
        "file_key",
        "photo_key",
        "cv_key",
    }
    assert not (_keys(json.loads(text)) & secret_keys)
    # Sara's phone, email and headline are hers, not Ali's to take.
    assert "+923009999999" not in text
    assert "sara@example.com" not in text
    assert "Sara's secret" not in text


async def test_each_person_gets_only_their_own(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    await _setup_with_data(client, sender)
    tariq = await user(client, "tariq")

    data = (await client.get(EXPORT_URL, headers=tariq[0])).json()

    assert data["account"]["email"] == "tariq@example.com"
    assert data["connections"] == []
    assert data["endorsements_written"] == data["endorsements_received"] == []
    assert "Ali" not in json.dumps(data)


async def test_it_is_limited(client: AsyncClient, clean_users_table: None, limiter) -> None:
    ali, _ = await user(client, "ali")

    codes = [(await client.get(EXPORT_URL, headers=ali)).status_code for _ in range(4)]

    assert codes == [200, 200, 200, 429]


async def test_every_table_with_a_user_in_it_is_exported_or_explained(
    client: AsyncClient, clean_users_table: None
) -> None:
    """A new table that holds a user id fails here until someone decides."""
    holding = {
        table.name
        for table in Base.metadata.sorted_tables
        for fk in table.foreign_keys
        if fk.column.table.name == "users"
    }

    assert holding == set(EXPORTED) | set(NOT_EXPORTED)
    ali, _ = await user(client, "ali")
    data = (await client.get(EXPORT_URL, headers=ali)).json()
    for key in set(EXPORTED.values()):
        assert key in data, f"the export has no {key}"
