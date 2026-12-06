"""Tests for the rule that tests never run on the development database."""

import pytest

from tests.database_guard import test_database_url as choose_url

DEV = "postgresql+asyncpg://postgres:secret%40pw@localhost:5432/patron"


def test_the_development_database_gets_a_test_twin() -> None:
    assert choose_url(DEV) == "postgresql+asyncpg://postgres:secret%40pw@localhost:5432/patron_test"


def test_a_database_that_is_already_a_test_database_is_kept() -> None:
    url = "postgresql+asyncpg://postgres:postgres@localhost:5432/patron_test"

    assert choose_url(url) == url


def test_everything_but_the_name_is_kept() -> None:
    url = choose_url("postgresql+asyncpg://me:p%3Aw@db.internal:6543/hireloop?ssl=require")

    assert url == "postgresql+asyncpg://me:p%3Aw@db.internal:6543/hireloop_test?ssl=require"


def test_an_explicit_test_database_wins() -> None:
    other = "postgresql+asyncpg://postgres:postgres@localhost:5432/scratch_test"

    assert choose_url(DEV, other) == other


@pytest.mark.parametrize("name", ["patron", "patron_test_backup", "test", "prod"])
def test_an_explicit_database_not_named_for_tests_is_refused(name: str) -> None:
    with pytest.raises(RuntimeError, match="must end in"):
        choose_url(DEV, f"postgresql+asyncpg://postgres:postgres@localhost:5432/{name}")


def test_these_tests_are_running_on_a_test_database() -> None:
    # The real check: the engine every test uses points at a *_test database.
    from app.core.config import get_settings

    assert get_settings().database_url.rsplit("/", 1)[-1].split("?")[0].endswith("_test")
