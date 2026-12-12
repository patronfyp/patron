"""Deleting your own account (#224, ADR 0035)."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text

from app.core.database import Base, SessionLocal
from app.modules.companies.models import Company, CompanyMember
from app.modules.endorsements.models import Endorsement
from app.modules.jobs.models import Job
from tests.auth.helpers import COOKIE, signed_in
from tests.companies.helpers import garner_owner, join_garner
from tests.connections.helpers import ME_URL, PASSWORD, connect, user
from tests.endorsements.helpers import open_job, recommend, setup
from tests.fakes import MemoryStorage, RecordingSender
from tests.profiles.account_helpers import (
    COMPANY_ME_URL,
    LOGO_URL,
    PNG,
    delete_account,
    make_passwordless,
    upload_everything,
    user_row,
)

# --- who may do it --------------------------------------------------------------


async def test_it_needs_a_token(client: AsyncClient) -> None:
    assert (await delete_account(client, {}, password=PASSWORD)).status_code == 401


async def test_a_wrong_or_missing_password_deletes_nothing(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali")

    for body in ({"password": "not-the-password"}, {}, {"email": "ali@example.com"}):
        response = await delete_account(client, ali, **body)
        assert response.status_code == 400

    assert await user_row(ali_id) is not None
    assert (await client.get(ME_URL, headers=ali)).status_code == 200


async def test_the_right_password_deletes_the_account(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali")

    response = await delete_account(client, ali, password=PASSWORD)

    assert response.status_code == 204
    assert await user_row(ali_id) is None
    # The access token is still well-formed, but its owner is gone.
    assert (await client.get(ME_URL, headers=ali)).status_code == 401
    login = await client.post(
        "/api/v1/auth/login", json={"email": "ali@example.com", "password": PASSWORD}
    )
    assert login.status_code == 401


async def test_without_a_password_you_type_your_own_email(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali")
    await make_passwordless(ali_id)

    assert (await delete_account(client, ali, password="anything")).status_code == 400
    assert (await delete_account(client, ali, email="sara@example.com")).status_code == 400
    assert (await delete_account(client, ali)).status_code == 400
    assert await user_row(ali_id) is not None

    assert (await delete_account(client, ali, email="  ALI@example.com ")).status_code == 204
    assert await user_row(ali_id) is None


async def test_it_is_limited_because_it_is_a_way_to_guess_the_password(
    client: AsyncClient, clean_users_table: None, limiter
) -> None:
    ali, _ = await user(client, "ali")

    codes = [(await delete_account(client, ali, password="wrong")).status_code for _ in range(6)]

    assert codes == [400, 400, 400, 400, 400, 429]


# --- sessions ---------------------------------------------------------------------


async def test_every_session_ends_and_the_cookie_is_cleared(
    client: AsyncClient, clean_users_table: None
) -> None:
    await signed_in(client)
    access = (
        await client.post(
            "/api/v1/auth/login", json={"email": "ali@example.com", "password": PASSWORD}
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {access}"}

    response = await delete_account(client, headers, password=PASSWORD)

    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "Max-Age=0" in cookie
    refresh = await client.post("/api/v1/auth/refresh", headers={"X-Requested-With": "patron"})
    assert refresh.status_code == 401
    async with SessionLocal() as session:
        left = await session.scalar(text("SELECT count(*) FROM refresh_tokens"))
    assert left == 0


# --- files ------------------------------------------------------------------------


async def test_photo_cv_and_documents_are_removed_from_storage(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage
) -> None:
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    await upload_everything(client, ali)
    await upload_everything(client, sara)
    assert len(storage.files) == 6

    assert (await delete_account(client, ali, password=PASSWORD)).status_code == 204

    # Only Sara's three files are left.
    assert len(storage.files) == 3


async def test_a_file_that_cannot_be_removed_does_not_undo_the_deletion(
    client: AsyncClient, clean_users_table: None, storage: MemoryStorage, caplog
) -> None:
    ali, ali_id = await user(client, "ali")
    await upload_everything(client, ali)

    async def broken(key: str) -> None:
        raise OSError("disk is gone")

    storage.delete = broken  # type: ignore[method-assign]

    response = await delete_account(client, ali, password=PASSWORD)

    assert response.status_code == 204
    assert await user_row(ali_id) is None
    assert "Could not delete stored file" in caplog.text


# --- what others hold about you ---------------------------------------------------


async def test_endorsements_on_both_sides_go_and_others_are_untouched(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _owner, job_id, ali, sara = await setup(client, sender)
    tariq = await user(client, "tariq")
    await connect(client, tariq, sara)
    assert (await recommend(client, ali, sara, job_id)).status_code == 201
    assert (await recommend(client, sara, ali, job_id)).status_code == 201
    assert (await recommend(client, tariq, sara, job_id)).status_code == 201

    assert (await delete_account(client, ali[0], password=PASSWORD)).status_code == 204

    async with SessionLocal() as session:
        rows = (await session.scalars(select(Endorsement))).all()
    # Written by Ali and received by Ali are gone; Tariq's for Sara stays.
    assert [(str(r.endorser_id), str(r.candidate_id)) for r in rows] == [(tariq[1], sara[1])]
    assert (await user_row(sara[1])) is not None
    people = await client.get("/api/v1/connections", headers=sara[0])
    assert "Ali" not in people.text


# --- companies --------------------------------------------------------------------


async def _companies_and_jobs() -> tuple[int, int]:
    async with SessionLocal() as session:
        companies = len((await session.scalars(select(Company))).all())
        jobs = len((await session.scalars(select(Job))).all())
    return companies, jobs


async def test_a_sole_owner_takes_the_company_and_its_jobs_with_them(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    owner = await garner_owner(client, sender)
    await open_job(client, owner)
    await client.put(LOGO_URL, headers=owner, files={"file": ("logo.png", PNG, "image/png")})
    assert len(storage.files) == 1

    assert (await delete_account(client, owner, password=PASSWORD)).status_code == 204

    assert await _companies_and_jobs() == (0, 0)
    assert storage.files == {}


async def test_the_longest_standing_recruiter_takes_over_a_company(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await open_job(client, owner)
    first = await join_garner(client, owner, sender, "first@garner.com", "recruiter")
    await join_garner(client, owner, sender, "second@garner.com", "hiring_manager")

    assert (await delete_account(client, owner, password=PASSWORD)).status_code == 204

    assert await _companies_and_jobs() == (1, 1)
    company = await client.get(COMPANY_ME_URL, headers=first)
    assert company.json()["my_role"] == "owner"
    async with SessionLocal() as session:
        roles = sorted((await session.scalars(select(CompanyMember.role))).all())
    assert roles == ["hiring_manager", "owner"]


async def test_with_another_owner_nobody_is_promoted(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    # A recruiter who joined first, then a second owner: the second must be enough.
    await join_garner(client, owner, sender, "early@garner.com", "recruiter")
    co_owner = await join_garner(client, owner, sender, "co@garner.com", "recruiter")
    async with SessionLocal() as session:
        await session.execute(
            text(
                "UPDATE company_members SET role='owner' WHERE user_id = "
                "(SELECT id FROM users WHERE email = 'co@garner.com')"
            )
        )
        await session.commit()

    assert (await delete_account(client, owner, password=PASSWORD)).status_code == 204

    async with SessionLocal() as session:
        roles = sorted((await session.scalars(select(CompanyMember.role))).all())
    assert roles == ["owner", "recruiter"]
    assert (await client.get(COMPANY_ME_URL, headers=co_owner)).json()["my_role"] == "owner"


async def test_a_hiring_manager_can_take_over_when_there_is_no_recruiter(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    manager = await join_garner(client, owner, sender, "hm@garner.com", "hiring_manager")

    assert (await delete_account(client, owner, password=PASSWORD)).status_code == 204

    assert await _companies_and_jobs() == (1, 0)
    assert (await client.get(COMPANY_ME_URL, headers=manager)).json()["my_role"] == "owner"


async def test_an_owner_with_only_interviewers_left_closes_the_company(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await join_garner(client, owner, sender, "iv@garner.com", "interviewer")

    assert (await delete_account(client, owner, password=PASSWORD)).status_code == 204

    assert await _companies_and_jobs() == (0, 0)


async def test_a_member_who_leaves_does_not_touch_the_company(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await open_job(client, owner)
    member = await join_garner(client, owner, sender, "m@garner.com", "recruiter")

    assert (await delete_account(client, member, password=PASSWORD)).status_code == 204

    assert await _companies_and_jobs() == (1, 1)
    assert (await client.get(COMPANY_ME_URL, headers=owner)).json()["my_role"] == "owner"


# --- nothing is left --------------------------------------------------------------


async def test_nothing_that_refers_to_the_user_is_left_anywhere(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    """Walks the schema, so a table added later is checked without anyone remembering."""
    _owner, job_id, ali, sara = await setup(client, sender)
    await upload_everything(client, ali[0])
    await recommend(client, ali, sara, job_id)
    await recommend(client, sara, ali, job_id)
    await client.post(f"/api/v1/jobs/{job_id}/save", headers=ali[0])
    await client.patch("/api/v1/profile/me", headers=ali[0], json={"headline": "Engineer"})
    await signed_in(client, "extra@example.com")  # sessions of someone else

    assert (await delete_account(client, ali[0], password=PASSWORD)).status_code == 204

    ali_id = uuid.UUID(ali[1])
    async with SessionLocal() as session:
        for table in Base.metadata.sorted_tables:
            for fk in table.foreign_keys:
                if fk.column.table.name != "users":
                    continue
                # Names come from our own schema, never from input.
                query = f'SELECT count(*) FROM "{table.name}" WHERE "{fk.parent.name}" = :id'  # noqa: S608
                count = await session.scalar(text(query), {"id": ali_id})
                assert count == 0, f"{table.name}.{fk.parent.name} still refers to the user"
    assert storage.files == {}


@pytest.mark.parametrize("route", ["/api/v1/profile/me", "/api/v1/profile/me/export"])
async def test_the_routes_are_in_the_documented_api(client: AsyncClient, route: str) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert route in paths
