"""The refresh-token cookie (ADR 0034). Kept apart from the router so other
modules - deleting an account ends the session - can clear it too."""

from fastapi import Response

from app.core.config import get_settings

from .service import IssuedSession

# The refresh token lives in this cookie, out of reach of page scripts.
REFRESH_COOKIE = "patron_refresh"


def _cookie_path() -> str:
    # Only the auth endpoints ever need to see it.
    return f"{get_settings().api_v1_prefix}/auth"


def set_refresh_cookie(response: Response, issued: IssuedSession) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=issued.refresh_token,
        # "Keep me signed in" off: a session cookie, gone when the browser closes.
        max_age=settings.refresh_token_expire_days * 86400 if issued.persistent else None,
        path=_cookie_path(),
        httponly=True,
        samesite=settings.refresh_cookie_samesite,
        # Only in production: plain-HTTP clients (dev, CI) drop Secure cookies.
        secure=settings.app_env == "production",
    )


def clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=_cookie_path(),
        httponly=True,
        samesite=settings.refresh_cookie_samesite,
        secure=settings.app_env == "production",
    )
