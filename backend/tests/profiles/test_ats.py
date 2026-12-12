"""Tests for the rule-based ATS score (Module 10.1)."""

from app.modules.profiles import ats

STRONG_CV = "\n".join(
    [
        "Sana Khan",
        "sana@example.com | +92 300 1234567",
        "Professional Summary",
        "Backend developer. " + "word " * 250,
        "Work Experience",
        "\u2022 Cut page load time by 40%",
        "\u2022 Served 2,000 users",
        "\u2022 Saved PKR 50000 a month",
        "- Wrote the deployment scripts",
        "- Reviewed pull requests",
        "Education",
        "BS Computer Science",
        "Technical Skills",
        "Python, Django",
    ]
)


def _points(text: str) -> dict[str, int]:
    return {check.label: check.points for check in ats.checks(text)}


def test_a_cv_with_everything_scores_full_marks_and_needs_no_tips() -> None:
    checks = ats.checks(STRONG_CV)

    assert sum(check.points for check in checks) == 100
    assert all(check.tip is None for check in checks)


def test_a_bare_cv_is_told_what_to_add() -> None:
    checks = ats.checks("I have experience with Python and good communication skills.")

    # A sentence that uses the words is not a section heading.
    assert sum(check.points for check in checks) == 0
    assert all(check.tip for check in checks)


def test_partial_work_earns_partial_points() -> None:
    points = _points("Projects\n- Built an app used by 30 students\n- Added login\nme@example.com")

    assert points["Experience section"] == 10  # projects count, for students
    assert points["Measurable results"] == 7
    assert points["Bullet points"] == 8
    assert points["Contact details"] == 5


def test_years_are_neither_results_nor_a_phone_number() -> None:
    points = _points("Engineer 2019 - 2023\nBS 2015-2019")

    assert points["Measurable results"] == 0
    assert points["Contact details"] == 0
