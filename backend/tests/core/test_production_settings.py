"""What production refuses, and what it hides (#221). Settings are built in
memory; one test starts a real production app in its own process."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.core.config import Settings

BACKEND = Path(__file__).parents[2]
DATABASE_URL = "postgresql+asyncpg://u:p@localhost/db"

# A complete, safe production setup. Each test changes one thing.
SAFE = {
    "secret_key": "x" * 40,
    "database_url": DATABASE_URL,
    "app_env": "production",
    "debug": False,
    "cors_origins": "https://app.example.com",
    "frontend_url": "https://app.example.com",
    "redis_url": "redis://cache.example.com:6379/0",
    "email_backend": "resend",
    "linkedin_redirect_uri": "https://api.example.com/api/v1/auth/linkedin/callback",
}


def settings(**changes) -> Settings:
    # `_env_file=None`: whatever is in this machine's .env is not part of the test.
    return Settings(_env_file=None, **{**SAFE, **changes})


def test_a_complete_production_setup_starts() -> None:
    assert settings().app_env == "production"


def test_linkedin_sign_in_may_be_left_out() -> None:
    assert settings(linkedin_redirect_uri="").linkedin_redirect_uri == ""


@pytest.mark.parametrize(
    ("change", "setting"),
    [
        ({"debug": True}, "DEBUG"),
        ({"cors_origins": "http://app.example.com"}, "CORS_ORIGINS"),
        ({"cors_origins": "https://localhost:5173"}, "CORS_ORIGINS"),
        ({"cors_origins": "https://app.example.com,http://127.0.0.1:5173"}, "CORS_ORIGINS"),
        ({"cors_origins": "*"}, "CORS_ORIGINS"),
        ({"frontend_url": "http://app.example.com"}, "FRONTEND_URL"),
        ({"frontend_url": "https://localhost:5173"}, "FRONTEND_URL"),
        ({"redis_url": ""}, "REDIS_URL"),
        ({"linkedin_redirect_uri": "http://api.example.com/cb"}, "LINKEDIN_REDIRECT_URI"),
        ({"linkedin_redirect_uri": "https://localhost:8000/cb"}, "LINKEDIN_REDIRECT_URI"),
    ],
)
def test_production_refuses_unsafe_settings(change: dict, setting: str) -> None:
    with pytest.raises(ValidationError, match=setting):
        settings(**change)


def test_every_problem_is_listed_at_once() -> None:
    with pytest.raises(ValidationError) as refused:
        settings(debug=True, redis_url="", frontend_url="http://localhost:5173")

    message = str(refused.value)
    assert "DEBUG" in message
    assert "REDIS_URL" in message
    assert "FRONTEND_URL" in message


def test_development_keeps_its_local_settings() -> None:
    """Everything production refuses is fine on a laptop. Nothing is left to the
    environment: CI sets APP_ENV=test, and a test must not depend on that."""
    local = Settings(
        _env_file=None,
        secret_key="x" * 40,
        database_url=DATABASE_URL,
        app_env="development",
        debug=True,
        cors_origins="http://localhost:5173",
        frontend_url="http://localhost:5173",
        redis_url="",
        email_backend="console",
        linkedin_redirect_uri="http://localhost:8000/api/v1/auth/linkedin/callback",
    )

    assert local.api_docs_enabled is True


def test_the_test_environment_is_not_production() -> None:
    local = settings(app_env="test", debug=True, redis_url="", cors_origins="http://localhost:5173")

    assert local.api_docs_enabled is True


@pytest.mark.parametrize("name", ["prod", "Production", "staging", ""])
def test_an_unknown_environment_name_stops_the_app(name: str) -> None:
    """A misspelt name must not quietly switch the production checks off."""
    with pytest.raises(ValidationError, match="app_env"):
        settings(app_env=name)


def test_production_does_not_publish_its_api_docs() -> None:
    """A real production app, started on its own: the endpoint list is a 404."""
    code = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "c = TestClient(app)\n"
        "print([c.get(p).status_code for p in ('/docs', '/redoc', '/openapi.json')])\n"
    )
    env = {
        **os.environ,
        **{key.upper(): str(value) for key, value in SAFE.items()},
        "DEBUG": "false",
        "RESEND_API_KEY": "re_not_a_real_key",
    }

    run = subprocess.run(  # noqa: S603 - our own interpreter and a fixed script
        [sys.executable, "-c", code],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert run.returncode == 0, run.stderr[-600:]
    assert run.stdout.strip().splitlines()[-1] == "[404, 404, 404]"


async def test_development_still_publishes_its_api_docs(client: AsyncClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert (await client.get(path)).status_code == 200
