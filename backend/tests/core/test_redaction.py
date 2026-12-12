"""Redaction (ADR 0027): contact details never reach the model, and long
text cannot make the patterns slow."""

import time

from app.core.redaction import has_email, has_phone, redact


def test_email_phone_link_and_name_are_taken_out() -> None:
    text = "Ali Khan, ali@example.com, +92 300 1234567, linkedin.com/in/alikhan"

    assert redact(text, "Ali Khan") == "[name], [email], [phone], [link]"


def test_years_are_not_a_phone_number() -> None:
    assert not has_phone("2019 - 2023")
    assert redact("Worked 2019 - 2023") == "Worked 2019 - 2023"


def test_a_very_long_digit_run_leaves_no_phone_number_behind() -> None:
    redacted = redact("1" * 60)

    assert not has_phone(redacted)


def test_long_text_without_a_match_is_fast() -> None:
    # Without limits on the patterns this takes minutes: every start position
    # is scanned to the end.
    texts = ["1" * 100_000, "a" * 100_000, "+" * 100_000, "a." * 50_000 + "@"]
    started = time.perf_counter()
    for text in texts:
        redact(text)
        has_email(text)
        has_phone(text)

    assert time.perf_counter() - started < 5
