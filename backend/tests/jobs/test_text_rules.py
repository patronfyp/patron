"""The text checks behind a job posting (#227). No database: text in, a message out.

Half of each list is what must be refused and half is what must get through:
a rule that stops a real salary or a technology name is worse than none.
"""

import pytest

from app.modules.jobs import text_rules


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Email us at hr@garner.com", "an email address"),
        ("Send your CV to jobs.team+lahore@garner.com.pk", "an email address"),
        ("Apply at https://garner.com/careers", "a link"),
        ("See www.garner.com for more", "a link"),
        ("Details on garner.com/careers", "a link"),
        ("Visit garner.pk", "a link"),
        ("Call +92 300 1234567", "a phone number"),
        ("Call 0300-1234567", "a phone number"),
        ("Call 0300 1234567", "a phone number"),
        ("Call 03001234567", "a phone number"),
        ("Call 042-35761234", "a phone number"),
        ("Call (042) 35761234", "a phone number"),
        ("Call 0092 300 1234567", "a phone number"),
        ("Call 923001234567", "a phone number"),
        ("Call +1 (415) 555-2671", "a phone number"),
    ],
)
def test_contact_details_are_found(text: str, kind: str) -> None:
    assert text_rules.contact_details(text) == kind


@pytest.mark.parametrize(
    "text",
    [
        "PKR 150000 - 200000 a month",
        "Rs. 80,000 - 120,000",
        "Between 1500000 and 2000000 a year",
        "2019 - 2023",
        "3-5 years of experience",
        "0-2 years of experience",
        "We use Node.js, ASP.NET, Vue.js, C++, C# and .NET",
        "ISO 27001 and Level 3 support",
        "Python 3.12+ and version 3.11",
        "Open 9:00 - 17:00, 24/7",
        "10 000 users a day",
        "A Ph.D. or a B.Sc. in Computer Science",
        "Experience with e.g. Python or i.e. Go",
        "Garner & Co. Ltd",
        "We love the team.We build things.",
        "Students and the team.Co-op welcome",
        "",
    ],
)
def test_ordinary_text_is_not_taken_for_contact_details(text: str) -> None:
    assert text_rules.contact_details(text) is None


def test_the_message_says_what_to_remove_and_where() -> None:
    message = text_rules.contact_problem("Mail hr@garner.com", "description")

    assert message.startswith("Remove an email address from the description.")
    assert text_rules.contact_problem("Plain text", "description") is None


@pytest.mark.parametrize(
    "title",
    [
        "URGENT HIRING",
        "QA ENGINEER",
        "SENIOR BACKEND ENGINEER",
        "Engineer!!!",
        "Engineer???",
        "Engineer...",
        "$$$ Engineer",
        # The Urdu word has no capitals; the English ones still shout.
        "SENIOR ENGINEER مہندس",
    ],
)
def test_a_title_that_shouts_or_piles_up_punctuation_is_found(title: str) -> None:
    assert text_rules.title_style_problem(title)


@pytest.mark.parametrize(
    "title",
    [
        "QA",
        "HR Manager",
        "SQL DBA",
        "C++ Developer",
        "C# Developer",
        "Node.js Engineer",
        "ASP.NET Developer",
        ".NET Developer",
        "Sr. QA Engineer",
        "Senior Engineer (Backend)",
        "Engineer!",
        "ڈیٹا اینالسٹ اور ڈیولپر",
    ],
)
def test_an_ordinary_title_is_fine(title: str) -> None:
    assert text_rules.title_style_problem(title) is None
