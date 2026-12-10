"""Auth endpoints: register, login, LinkedIn, roles, passwords."""

from typing import Annotated
from urllib.parse import quote

import jwt
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, LimiterDep
from app.core.config import get_settings
from app.core.database import get_session
from app.core.email import EmailSender, get_email_sender
from app.core.exceptions import AppError, ForbiddenError, UnauthorizedError
from app.core.rate_limit import (
    LOGIN_PER_EMAIL,
    LOGIN_PER_IP,
    PASSWORD_CHANGE_PER_USER,
    PASSWORD_RESET_CONFIRM_PER_IP,
    PASSWORD_RESET_PER_EMAIL,
    PASSWORD_RESET_PER_IP,
    REFRESH_PER_IP,
    REGISTER_PER_IP,
    client_ip,
)

from . import linkedin, service
from .schemas import (
    AccessTokenResponse,
    AddRoleRequest,
    LinkedInAuthorizeResponse,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequested,
    RegisterRequest,
    UserRead,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SenderDep = Annotated[EmailSender, Depends(get_email_sender)]

# The refresh token lives in this cookie, out of reach of page scripts (ADR 0034).
REFRESH_COOKIE = "patron_refresh"
# Cookie-based endpoints need this header: a form on another site cannot add it.
CSRF_HEADER = "x-requested-with"
CSRF_HEADER_VALUE = "patron"


def _cookie_path() -> str:
    # Only the auth endpoints ever need to see it.
    return f"{get_settings().api_v1_prefix}/auth"


def _set_refresh_cookie(response: Response, issued: service.IssuedSession) -> None:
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


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=_cookie_path(),
        httponly=True,
        samesite=settings.refresh_cookie_samesite,
        secure=settings.app_env == "production",
    )


async def _from_the_app_only(request: Request) -> None:
    """For endpoints that act on the refresh cookie: the browser attaches a cookie
    to any request, so only a call from our own frontend may use it (ADR 0034)."""
    refused = ForbiddenError("This request did not come from the app.")
    if request.headers.get(CSRF_HEADER) != CSRF_HEADER_VALUE:
        raise refused
    origin = request.headers.get("origin")
    if origin is not None and origin not in get_settings().cors_origin_list:
        raise refused


# Deliberately vague: the exact reason would only help an attacker.
_STATE_INVALID = "Your sign-in attempt has expired or is invalid. Please try again."


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register with email and password",
    responses={
        409: {"description": "An account with this email already exists"},
        422: {"description": "Validation failed - weak password, bad email, or an invalid role"},
        429: {"description": "Too many sign-ups from this IP"},
    },
)
async def register(
    payload: RegisterRequest, request: Request, session: SessionDep, limiter: LimiterDep
) -> UserRead:
    """Create an account with email and password (Module 1.2)."""
    await limiter.hit(REGISTER_PER_IP, client_ip(request))
    user = await service.register_user(session, payload)
    return UserRead.model_validate(user)


@router.post(
    "/login",
    response_model=AccessTokenResponse,
    summary="Log in with email and password",
    responses={
        401: {"description": "Invalid email or password"},
        429: {"description": "Too many attempts from this IP, or wrong passwords for this email"},
    },
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    limiter: LimiterDep,
) -> AccessTokenResponse:
    """Exchange email and password for an access token, in the body, and a refresh
    token, in an httpOnly cookie that outlives the browser unless `keep_signed_in`
    is false.

    Only wrong passwords count against the email; a correct one starts it over.
    """
    await limiter.hit(LOGIN_PER_IP, client_ip(request))
    await limiter.check(LOGIN_PER_EMAIL, payload.email)
    try:
        user = await service.authenticate_user(session, payload.email, payload.password)
    except UnauthorizedError:
        await limiter.hit(LOGIN_PER_EMAIL, payload.email)
        raise
    await limiter.clear(LOGIN_PER_EMAIL, payload.email)
    issued = await service.create_session(session, user, persistent=payload.keep_signed_in)
    _set_refresh_cookie(response, issued)
    return AccessTokenResponse(access_token=issued.access_token)


@router.post(
    "/refresh",
    response_model=AccessTokenResponse,
    summary="Use the refresh cookie to get a new access token",
    dependencies=[Depends(_from_the_app_only)],
    responses={
        401: {"description": "No cookie, or it is invalid, expired, used already or signed out"},
        403: {"description": "Not sent by the app (the X-Requested-With header or Origin)"},
        429: {"description": "Too many refreshes from this IP"},
    },
)
async def refresh(
    request: Request, response: Response, session: SessionDep, limiter: LimiterDep
) -> AccessTokenResponse:
    """A new access token, and a new refresh cookie in place of the old one, so
    the user stays signed in (Module 1.13). A token works once; showing an old one
    again ends that whole sign-in."""
    await limiter.hit(REFRESH_PER_IP, client_ip(request))
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise UnauthorizedError("Invalid or expired refresh token")
    issued = await service.refresh_session(session, token)
    _set_refresh_cookie(response, issued)
    return AccessTokenResponse(access_token=issued.access_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out this browser",
    dependencies=[Depends(_from_the_app_only)],
    responses={
        403: {"description": "Not sent by the app (the X-Requested-With header or Origin)"},
        429: {"description": "Too many from this IP"},
    },
)
async def logout(
    request: Request, response: Response, session: SessionDep, limiter: LimiterDep
) -> None:
    """Ends this browser's sign-in on the server and removes its cookie. Always
    204: with no cookie, or one already ended, there is nothing left to end."""
    await limiter.hit(REFRESH_PER_IP, client_ip(request))
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        await service.end_session(session, token)
    _clear_refresh_cookie(response)


@router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out everywhere",
    responses={401: {"description": "Missing, invalid or expired access token"}},
)
async def logout_all(current_user: CurrentUser, response: Response, session: SessionDep) -> None:
    """Ends every sign-in of this account, on every device. An access token
    already issued works until it expires (15 minutes)."""
    await service.end_all_sessions(session, current_user)
    _clear_refresh_cookie(response)


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the currently signed-in user",
    responses={
        401: {"description": "Missing, invalid or expired token"},
    },
)
async def me(current_user: CurrentUser) -> UserRead:
    """The user the bearer token belongs to."""
    return UserRead.model_validate(current_user)


def _linkedin_error_redirect(message: str) -> RedirectResponse:
    """Back to the login page with a reason - LinkedIn navigates here, so a JSON
    error would show as a raw page."""
    settings = get_settings()
    return RedirectResponse(f"{settings.frontend_url}/login?linkedin_error={quote(message)}")


@router.get(
    "/linkedin/authorize",
    response_model=LinkedInAuthorizeResponse,
    summary="Get the LinkedIn consent URL",
)
async def linkedin_authorize(response: Response) -> LinkedInAuthorizeResponse:
    """Start a LinkedIn sign-in: set the state cookie and return the consent URL.

    The cookie is what /callback checks against CSRF. No PKCE - ADR 0014.
    """
    settings = get_settings()
    state = linkedin.create_state_token()

    response.set_cookie(
        key=linkedin.STATE_COOKIE_NAME,
        value=state,
        max_age=int(linkedin.STATE_TOKEN_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        # Only in production: plain-HTTP clients (dev, CI) drop Secure cookies.
        secure=settings.app_env == "production",
    )
    authorize_url = linkedin.build_authorize_url(state=state)
    return LinkedInAuthorizeResponse(authorize_url=authorize_url)


@router.get(
    "/linkedin/callback",
    summary="LinkedIn redirects the browser here after consent",
    response_class=RedirectResponse,
)
async def linkedin_callback(
    request: Request,
    session: SessionDep,
    code: str | None = None,
    state: str | None = None,
) -> RedirectResponse:
    """Finish a LinkedIn sign-in and send the browser back signed in.

    The access token goes in the URL fragment, which never reaches server logs or a
    Referer; the refresh token in its httpOnly cookie.
    """
    cookie_state = request.cookies.get(linkedin.STATE_COOKIE_NAME)

    if not code or not state or not cookie_state or cookie_state != state:
        return _linkedin_error_redirect(_STATE_INVALID)

    try:
        linkedin.decode_state_token(state)
    except jwt.PyJWTError:
        return _linkedin_error_redirect(_STATE_INVALID)

    try:
        account = await linkedin.get_linkedin_account(code=code)
        user = await service.login_with_linkedin(session, account)
    except AppError as exc:
        return _linkedin_error_redirect(exc.detail)

    issued = await service.create_session(session, user)
    settings = get_settings()
    redirect = RedirectResponse(
        f"{settings.frontend_url}/auth/linkedin/callback#access_token={issued.access_token}"
    )
    # The refresh token goes in its cookie, never in the address.
    _set_refresh_cookie(redirect, issued)
    redirect.delete_cookie(linkedin.STATE_COOKIE_NAME)
    return redirect


@router.post(
    "/role",
    response_model=UserRead,
    summary="Add a role to your account",
    responses={422: {"description": "Not a role you can give yourself (admin is never allowed)"}},
)
async def add_role(
    payload: AddRoleRequest, current_user: CurrentUser, session: SessionDep
) -> UserRead:
    """Add candidate, referrer or recruiter to your roles. A LinkedIn sign-up
    picks its first role here."""
    user = await service.add_user_role(session, current_user, payload.role.value)
    return UserRead.model_validate(user)


@router.post(
    "/password/change",
    response_model=AccessTokenResponse,
    summary="Change my password",
    responses={
        400: {
            "description": "Current password is wrong, the new one is the same as the current "
            "one, or the account has no password yet (LinkedIn-only)"
        },
        401: {"description": "Missing, invalid or expired access token"},
        422: {"description": "New password is shorter than 8 or longer than 72 characters"},
        429: {"description": "Five tries in 15 minutes"},
    },
)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: CurrentUser,
    response: Response,
    session: SessionDep,
    limiter: LimiterDep,
) -> AccessTokenResponse:
    """Change your password (Module 1.8). Signs out every session, this one
    included, and starts a new one: use the returned access token, and the
    cookie replaces the old one. Wrong current passwords are limited like a login's."""
    await limiter.hit(PASSWORD_CHANGE_PER_USER, str(current_user.id))
    # Asked before the change ends this sign-in: the new one keeps its "keep me signed in".
    persistent = await service.session_is_persistent(session, request.cookies.get(REFRESH_COOKIE))
    issued = await service.change_password(
        session,
        current_user,
        payload.current_password,
        payload.new_password,
        persistent=persistent,
    )
    await limiter.clear(PASSWORD_CHANGE_PER_USER, str(current_user.id))
    _set_refresh_cookie(response, issued)
    return AccessTokenResponse(access_token=issued.access_token)


@router.post(
    "/password-reset/request",
    response_model=PasswordResetRequested,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a password reset link",
    responses={
        422: {"description": "Not a valid email address"},
        429: {"description": "Too many reset emails for this address or from this IP"},
    },
)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> PasswordResetRequested:
    """Email a reset link valid for 30 minutes. Always 202, so it never reveals
    which emails are registered (the limit counts unregistered emails too)."""
    await limiter.hit(PASSWORD_RESET_PER_IP, client_ip(request))
    await limiter.hit(PASSWORD_RESET_PER_EMAIL, payload.email)
    await service.request_password_reset(session, payload.email, sender)
    return PasswordResetRequested()


@router.post(
    "/password-reset/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Set a new password from a reset link",
    responses={
        400: {
            "description": "Token is unknown, expired, already used, or replaced by a newer link"
        },
        422: {"description": "New password is shorter than 8 or longer than 72 characters"},
        429: {"description": "Too many attempts from this IP"},
    },
)
async def confirm_password_reset(
    payload: PasswordResetConfirm, request: Request, session: SessionDep, limiter: LimiterDep
) -> None:
    """Set the new password from a reset link. Signs the account out everywhere."""
    await limiter.hit(PASSWORD_RESET_CONFIRM_PER_IP, client_ip(request))
    await service.confirm_password_reset(session, payload.token, payload.new_password)
