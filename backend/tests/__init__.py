"""The tests. Importing this package comes first, before any test module or
conftest, so the guard below runs before anything reads the settings."""

# Switches DATABASE_URL to the test database (`patron_test`), or refuses one
# not named *_test, so a test run can never empty the development database.
from tests import database_guard as _database_guard  # noqa: F401
