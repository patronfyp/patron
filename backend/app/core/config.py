"""Settings - the only place env vars are read. Use `get_settings()`."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 32 characters is 192 bits when generated with token_urlsafe(32).
MIN_SECRET_KEY_LENGTH = 32
# What .env.example ships with; copying it unchanged must not start the app.
PLACEHOLDER_SECRET_KEY = "replace-me-with-a-generated-secret"  # noqa: S105 - the value we refuse


# Not a free-text name: "prod" or "Production" would quietly switch the
# production checks off.
AppEnv = Literal["development", "test", "production"]

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "0.0.0.0"})  # noqa: S104 - a name we refuse


def _is_public_https(url: str) -> bool:
    """An https address that is not this machine."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and bool(host)
        and host not in _LOCAL_HOSTS
        and not host.endswith(".localhost")
    )


class Settings(BaseSettings):
    """From env vars, then `.env`. Case-insensitive: `APP_NAME` fills `app_name`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Patron API"
    app_env: AppEnv = "development"
    debug: bool = False

    api_v1_prefix: str = "/api/v1"

    # Comma-separated in `.env`; read it through `cors_origin_list`.
    cors_origins: str = "http://localhost:5173"

    # No defaults: a missing `.env` must fail at startup, not use a known key.
    secret_key: str
    database_url: str
    # Where tests run, if not `<database>_test`; its name must end in `_test`
    # (tests/database_guard.py). Empty means the default.
    test_database_url: str | None = None

    # Module 1.13.
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    # Which sites' requests carry the refresh cookie (ADR 0034). `lax` is right
    # when the app and the API share a site (app.patron.pk and api.patron.pk,
    # or localhost on two ports). Hosts on different sites need `none`.
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # LinkedIn OAuth (Module 1.1). Empty by default so the rest of the API
    # still starts without them.
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = ""

    # The frontend origin LinkedIn's callback redirects back to.
    frontend_url: str = "http://localhost:5173"

    # "console" prints emails; "resend" sends them. See app/core/email.py.
    email_backend: Literal["console", "resend"] = "console"
    # Resend only allows this sender until our own domain is verified.
    email_from: str = "PATRON <onboarding@resend.dev>"
    resend_api_key: str = ""

    # Local upload folder, relative to backend/.
    upload_dir: str = "uploads"

    # Rate-limit counters (ADR 0021). Empty turns rate limiting off.
    redis_url: str = "redis://localhost:6379/0"

    # AI features (Module 10, ADR 0027). Empty key: the app still starts and
    # every AI feature reports "unavailable" instead of failing.
    groq_api_key: str = ""
    # Any chat model Groq serves; check the Groq console if a call says it's gone.
    groq_model: str = "openai/gpt-oss-120b"
    # Seconds to wait for an answer before giving up.
    ai_timeout_seconds: float = 20.0

    @model_validator(mode="after")
    def _strong_secret_key(self) -> "Settings":
        # Every login token is signed with this key: a short or copied one lets
        # anyone mint tokens. Fail at startup, in every environment.
        if len(self.secret_key) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters. Generate one "
                'with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
            )
        if self.secret_key == PLACEHOLDER_SECRET_KEY:
            raise ValueError("SECRET_KEY is still the placeholder from .env.example")
        return self

    @model_validator(mode="after")
    def _real_email_in_production(self) -> "Settings":
        # The console backend logs working codes and reset links.
        if self.app_env == "production" and self.email_backend == "console":
            raise ValueError("EMAIL_BACKEND=console is not allowed when APP_ENV=production")
        return self

    @model_validator(mode="after")
    def _samesite_none_needs_https(self) -> "Settings":
        # Browsers drop a SameSite=None cookie that is not Secure, and the cookie
        # is only Secure in production: elsewhere it would just never arrive.
        if self.refresh_cookie_samesite == "none" and self.app_env != "production":
            raise ValueError("REFRESH_COOKIE_SAMESITE=none needs https, so APP_ENV=production")
        return self

    @model_validator(mode="after")
    def _safe_in_production(self) -> "Settings":
        """Settings made for a laptop must not reach a real server by accident
        (#221). Every problem is listed at once, so one restart fixes them all."""
        if self.app_env != "production":
            return self
        problems = []
        if self.debug:
            problems.append("DEBUG must be off")
        for origin in self.cors_origin_list:
            if not _is_public_https(origin):
                problems.append(f"CORS_ORIGINS must be https and not local (got {origin!r})")
        if not _is_public_https(self.frontend_url):
            problems.append(f"FRONTEND_URL must be https and not local (got {self.frontend_url!r})")
        if not self.redis_url:
            problems.append("REDIS_URL must be set: without it rate limits are off (ADR 0033)")
        # LinkedIn sign-in is optional; when it is set up, it must call back over https.
        if self.linkedin_redirect_uri and not _is_public_https(self.linkedin_redirect_uri):
            problems.append("LINKEDIN_REDIRECT_URI must be https and not local")
        if problems:
            raise ValueError("Unsafe settings for APP_ENV=production: " + "; ".join(problems))
        return self

    @property
    def api_docs_enabled(self) -> bool:
        """Swagger UI and the OpenAPI file list every endpoint: development only."""
        return self.app_env != "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached so `.env` is parsed once per process."""
    return Settings()
