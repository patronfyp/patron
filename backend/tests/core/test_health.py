"""Tests for /health - a simple Arrange, Act, Assert example to copy."""

from httpx import AsyncClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_session
from app.main import app


async def test_health_returns_ok(client: AsyncClient) -> None:
    """The endpoint responds 200 and reports the service as healthy."""
    # Act
    response = await client.get("/health")

    # Assert
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


async def test_health_says_only_that_it_is_ok(client: AsyncClient) -> None:
    """It names no environment, database or version: nothing for a stranger to learn."""
    response = await client.get("/health")

    assert response.json() == {"status": "ok"}


async def test_health_answers_503_when_the_database_is_down(client: AsyncClient) -> None:
    """The health check actually queries the database, not just the app.

    This is the part worth testing: an API that answers while its database is
    down must not report itself as healthy, and a monitor that only reads the
    status code must see it.
    """

    class BrokenSession:
        async def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    async def broken_session():
        yield BrokenSession()

    app.dependency_overrides[get_session] = broken_session
    try:
        response = await client.get("/health")
    finally:
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    """A negative test: asserting what the system refuses to do.

    Tests that only cover the happy path miss most real bugs.
    """
    response = await client.get("/this-route-does-not-exist")

    assert response.status_code == 404
