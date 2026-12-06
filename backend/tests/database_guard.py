"""Tests run on their own database, never the one the app is developed on.

Many tests start with `TRUNCATE TABLE users CASCADE`. On the development
database that deleted every real account, a LinkedIn sign-in included, each
time the tests ran. So:

- the tests' database is the configured one with `_test` added to its name
  (`patron` -> `patron_test`), or `TEST_DATABASE_URL` if set;
- a database whose name doesn't end in `_test` is refused, whichever way it was
  chosen, so this cannot happen by a slip;
- CI already uses `patron_test`, and keeps it.

`tests/conftest.py` imports this module before anything that reads the
settings, so the app, its engine and every test see the test database.
Importing it is what switches it.
"""

import os

from sqlalchemy.engine import make_url

SUFFIX = "_test"


def test_database_url(configured: str, override: str | None = None) -> str:
    """The URL the tests should use.

    `override` (TEST_DATABASE_URL) must name a `_test` database. Otherwise the
    configured URL's database gets `_test` added, if it doesn't end in it.
    """
    if override:
        url = make_url(override)
        if not (url.database or "").endswith(SUFFIX):
            raise RuntimeError(
                f"TEST_DATABASE_URL names the database {url.database!r}. Tests empty their "
                f"database, so its name must end in {SUFFIX!r}."
            )
        return url.render_as_string(hide_password=False)
    url = make_url(configured)
    name = url.database or ""
    if not name.endswith(SUFFIX):
        url = url.set(database=name + SUFFIX)
    return url.render_as_string(hide_password=False)


def point_at_test_database() -> str:
    """Set DATABASE_URL to the test database, for this process, and return it."""
    # A fresh Settings reads the environment and backend/.env as the app does,
    # without filling the cache the engine's settings come from.
    from app.core.config import Settings

    settings = Settings()
    url = test_database_url(settings.database_url, settings.test_database_url)
    os.environ["DATABASE_URL"] = url
    return url


TEST_DATABASE_URL = point_at_test_database()

HOW_TO_CREATE = "uv run python scripts/setup_test_db.py"


async def check_schema(url: str) -> str | None:
    """Why the test database isn't ready, or None when it is: it must exist
    and be on the latest migration."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            current = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar()
    except Exception as exc:
        name = make_url(url).database
        return (
            f"The test database {name!r} isn't ready ({type(exc).__name__}). Run: {HOW_TO_CREATE}"
        )
    finally:
        await engine.dispose()
    if current != head:
        name = make_url(url).database
        return (
            f"The test database {name!r} is on migration {current}, the code is on {head}. "
            f"Run: {HOW_TO_CREATE}"
        )
    return None
