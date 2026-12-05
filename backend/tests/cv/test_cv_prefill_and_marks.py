"""Tests for starting a CV from the profile and for verified marks (#167,
Module 2.5 and 2.11, ADR 0030 decision 6)."""

from httpx import AsyncClient

from tests.connections.helpers import count_queries, user, verify

URL = "/api/v1/cvs"
LUMS = "Lahore University of Management Sciences (LUMS)"
NUST = "National University of Sciences and Technology (NUST)"
PROFILE = {
    "headline": "Backend developer",
    "city": "Lahore",
    "phone": "+92 300 1234567",
    "linkedin_url": "https://www.linkedin.com/in/ali",
    "bio": "I build APIs.",
    "university": LUMS,
    "degree": "BSc Computer Science",
    "graduation_year": 2024,
    "employer_name": "Garner",
    "job_title": "Software Engineer",
    "skills": ["Python", "FastAPI"],
}


async def _create(client: AsyncClient, headers: dict, **extra) -> dict:
    response = await client.post(URL, headers=headers, json={"name": "My CV", **extra})
    assert response.status_code == 201, response.text
    return response.json()


async def _save(client: AsyncClient, headers: dict, cv: dict, data: dict) -> dict:
    response = await client.put(
        f"{URL}/{cv['id']}", headers=headers, json={"version": cv["version"], "data": data}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_new_cv_starts_from_the_profile(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali", **PROFILE)

    data = (await _create(client, ali))["data"]

    assert data["basics"] == {
        "full_name": "Ali",
        "headline": "Backend developer",
        "city": "Lahore",
        "email": "ali@example.com",
        # As the profile stores it.
        "phone": "+923001234567",
        "links": ["https://www.linkedin.com/in/ali"],
    }
    assert data["summary"] == "I build APIs."
    assert data["skills"] == ["Python", "FastAPI"]
    assert data["education"] == [
        {
            "title": "BSc Computer Science",
            "organisation": LUMS,
            "location": "",
            "start": None,
            "end": "2024",
            "current": False,
            "bullets": [],
        }
    ]
    assert data["experience"][0]["title"] == "Software Engineer"
    assert data["experience"][0]["organisation"] == "Garner"
    assert data["experience"][0]["current"] is True


async def test_a_blank_cv_has_nothing_from_the_profile(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali", **PROFILE)

    data = (await _create(client, ali, prefill=False))["data"]

    assert data["basics"]["full_name"] == ""
    assert data["education"] == []
    assert data["skills"] == []


async def test_a_profile_with_little_in_it_gives_a_cv_with_little_in_it(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    data = (await _create(client, ali))["data"]

    assert data["basics"]["full_name"] == "Ali"
    assert data["basics"]["email"] == "ali@example.com"
    assert data["basics"]["links"] == []
    assert data["education"] == []
    assert data["experience"] == []


async def test_a_confirmed_university_email_marks_that_university(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    await verify(ali_id, "university", "ali@lums.edu.pk")

    cv = await _create(client, ali)

    assert cv["marks"]["education"] == [{"domain": "lums.edu.pk"}]


async def test_no_confirmed_email_means_no_marks(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali", **PROFILE)

    cv = await _create(client, ali)

    assert cv["marks"] == {"education": [None], "experience": [None]}


async def test_writing_another_school_gives_no_mark_even_with_a_confirmed_email(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    await verify(ali_id, "university", "ali@lums.edu.pk")
    cv = await _create(client, ali)
    lums = cv["data"]["education"][0]
    nust = {**lums, "organisation": NUST}
    made_up = {**lums, "organisation": "Harvard University"}

    saved = await _save(
        client,
        ali,
        cv,
        {
            **cv["data"],
            "education": [
                lums,
                nust,
                made_up,
                {**lums, "organisation": "  lahore UNIVERSITY of management sciences (lums) "},
            ],
        },
    )

    assert saved["marks"]["education"] == [
        {"domain": "lums.edu.pk"},
        None,
        None,
        {"domain": "lums.edu.pk"},
    ]


async def test_a_mark_cannot_be_typed_into_the_cv(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali", **PROFILE)
    cv = await _create(client, ali)
    entry = {**cv["data"]["education"][0], "verified": True}

    forged_entry = await client.put(
        f"{URL}/{cv['id']}",
        headers=ali,
        json={"version": 1, "data": {**cv["data"], "education": [entry]}},
    )
    forged_marks = await client.put(
        f"{URL}/{cv['id']}",
        headers=ali,
        json={
            "version": 1,
            "data": cv["data"],
            "marks": {"education": [{"domain": "lums.edu.pk"}]},
        },
    )

    assert forged_entry.status_code == 422
    assert forged_marks.status_code == 422


async def test_a_confirmed_work_email_marks_the_profile_employer_and_names_its_domain(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    await verify(ali_id, "employer", "ali@garner.com")
    cv = await _create(client, ali)
    garner = cv["data"]["experience"][0]
    other = {**garner, "organisation": "Google"}

    saved = await _save(client, ali, cv, {**cv["data"], "experience": [garner, other]})

    assert cv["marks"]["experience"] == [{"domain": "garner.com"}]
    assert saved["marks"]["experience"] == [{"domain": "garner.com"}, None]


async def test_marks_follow_the_entries_and_are_never_stored(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    cv = await _create(client, ali)
    before = cv["marks"]["education"]
    # Confirmed after the CV was made: the next read shows it.
    await verify(ali_id, "university", "ali@lums.edu.pk")

    after = (await client.get(f"{URL}/{cv['id']}", headers=ali)).json()

    assert before == [None]
    assert after["marks"]["education"] == [{"domain": "lums.edu.pk"}]
    assert "marks" not in after["data"]


async def test_a_conflict_returns_the_saved_copy_with_its_marks(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    await verify(ali_id, "university", "ali@lums.edu.pk")
    cv = await _create(client, ali)
    await _save(client, ali, cv, cv["data"])

    stale = await client.put(
        f"{URL}/{cv['id']}", headers=ali, json={"version": 1, "data": cv["data"]}
    )

    assert stale.status_code == 409
    assert stale.json()["current"]["marks"]["education"] == [{"domain": "lums.edu.pk"}]


async def test_reading_a_cv_runs_the_same_queries_whatever_its_number_of_entries(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, ali_id = await user(client, "ali", **PROFILE)
    await verify(ali_id, "university", "ali@lums.edu.pk")
    await verify(ali_id, "employer", "ali@garner.com")
    cv = await _create(client, ali)
    url = f"{URL}/{cv['id']}"
    one = await count_queries(client, url, ali)
    data = cv["data"]
    await _save(
        client,
        ali,
        cv,
        {**data, "education": data["education"] * 10, "experience": data["experience"] * 10},
    )

    ten = await count_queries(client, url, ali)

    assert ten == one
