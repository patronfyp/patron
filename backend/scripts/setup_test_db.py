"""Create the test database (patron_test) if it is missing, and bring it to
the latest migration. Run it once, and again after a new migration:

    uv run python scripts/setup_test_db.py

It never touches the development database: the name it works on always ends
in `_test` (see tests/database_guard.py).
"""

import asyncio
import sys
from pathlib import Path

# So `tests` and `app` import when run from backend/ as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from tests.database_guard import TEST_DATABASE_URL


async def create_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    name = url.database
    # Connect to the server's own "postgres" database to create ours.
    admin = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as conn:
            exists = (
                await conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}
                )
            ).scalar()
            if exists:
                print(f"Database {name!r} exists.")
            else:
                await conn.execute(text(f'CREATE DATABASE "{name}"'))
                print(f"Created database {name!r}.")
    finally:
        await admin.dispose()


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")
    print("Migrations are up to date.")


if __name__ == "__main__":
    asyncio.run(create_database())
    migrate()
