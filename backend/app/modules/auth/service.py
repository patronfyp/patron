"""Business rules for sign-up, sign-in, sessions and passwords."""

import hashlib
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.email import EmailDeliveryError, EmailSender
from app.core.email_layout import compose
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password

from . import repository
from .linkedin import LinkedInAccount
from .models import AuthProvider, RefreshToken, User
from .schemas import RegisterRequest

logger = logging.getLogger(__name__)

# One message for every login failure, so it never reveals which emails exist.
_INVALID_CREDENTIALS = "Invalid email or password"


async def register_user(session: AsyncSession, payload: RegisterRequest) -> User:
    """Create an account from email + password (Module 1.2). 409 if taken."""
    # Lowercased here too, so the duplicate check matches what the model stores.
    normalised_email = payload.email.strip().lower()

    existing = await repository.get_by_email(session, normalised_email)
    if existing is not None:
        raise ConflictError("An account with this email already exists")

    password_hash = hash_password(payload.password)
    return await repository.create_user(session, payload, password_hash)


# --- Sessions (ADR 0034) ----------------------------------------------------

# A token used again within this long of being replaced is two requests from one
# browser sent at once (two tabs), not theft.
REFRESH_REUSE_LEEWAY = timedelta(seconds=10)
_INVALID_REFRESH = "Invalid or expired refresh token"


@dataclass(frozen=True)
class IssuedSession:
    """A signed-in session: the access token goes in the response body, the
    refresh token only in the cookie."""

    access_token: str
    refresh_token: str
    persistent: bool


def _hash_refresh_token(token: str) -> str:
    """Plain SHA-256 is enough: the token is 256 random bits."""
    return hashlib.sha256(token.encode()).hexdigest()


async def _issue(
    session: AsyncSession,
    user: User,
    *,
    family_id: uuid.UUID,
    persistent: bool,
    replaces: RefreshToken | None = None,
) -> IssuedSession:
    now = datetime.now(UTC)
    refresh_token = secrets.token_urlsafe(32)
    await repository.add_refresh_token(
        session,
        user_id=user.id,
        family_id=family_id,
        token_hash=_hash_refresh_token(refresh_token),
        persistent=persistent,
        expires_at=now + timedelta(days=get_settings().refresh_token_expire_days),
        now=now,
        replaces=replaces,
    )
    return IssuedSession(create_access_token(user.id), refresh_token, persistent)


async def create_session(
    session: AsyncSession, user: User, *, persistent: bool = True
) -> IssuedSession:
    """A new sign-in for a user already authenticated - by password or LinkedIn."""
    return await _issue(session, user, family_id=uuid.uuid4(), persistent=persistent)


async def refresh_session(session: AsyncSession, refresh_token: str) -> IssuedSession:
    """Exchange a refresh token for a new access token and the next refresh token.

    A token works once. Shown again after it was replaced, it means a copy is
    out there, so the whole sign-in ends and the real user signs in again. The
    user is checked again, so a deactivated account stops here.
    """
    now = datetime.now(UTC)
    row = await repository.get_refresh_token(session, _hash_refresh_token(refresh_token), lock=True)
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        raise UnauthorizedError(_INVALID_REFRESH)

    replaces: RefreshToken | None = row
    if row.rotated_at is not None:
        if now - row.rotated_at > REFRESH_REUSE_LEEWAY:
            await repository.revoke_family(session, row.family_id, now)
            logger.warning("A used refresh token was shown again; its sign-in was ended")
            raise UnauthorizedError(_INVALID_REFRESH)
        # Two tabs at once: this one gets its own next token, the first is left alone.
        replaces = None

    user = await repository.get_by_id(session, row.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(_INVALID_REFRESH)
    return await _issue(
        session, user, family_id=row.family_id, persistent=row.persistent, replaces=replaces
    )


async def session_is_persistent(session: AsyncSession, refresh_token: str | None) -> bool:
    """Whether the sign-in behind this cookie is a "keep me signed in" one. With
    no cookie, or one we do not know, the usual answer: yes."""
    if not refresh_token:
        return True
    row = await repository.get_refresh_token(session, _hash_refresh_token(refresh_token))
    return row.persistent if row is not None else True


async def end_session(session: AsyncSession, refresh_token: str) -> None:
    """Sign out this browser: its whole sign-in stops working. An unknown token
    is not an error - there is nothing left to end."""
    row = await repository.get_refresh_token(session, _hash_refresh_token(refresh_token))
    if row is not None:
        await repository.revoke_family(session, row.family_id, datetime.now(UTC))


async def end_all_sessions(session: AsyncSession, user: User) -> None:
    """Sign out everywhere. Access tokens already out last until they expire (15 minutes)."""
    await repository.revoke_all_refresh_tokens(session, user.id, datetime.now(UTC))


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User:
    """The user for these credentials, or 401. A LinkedIn-only user fails the same way."""
    user = await repository.get_by_email(session, email.strip().lower())

    if user is None or user.password is None or not verify_password(password, user.password):
        raise UnauthorizedError(_INVALID_CREDENTIALS)

    return user


async def login_with_linkedin(session: AsyncSession, account: LinkedInAccount) -> User:
    """Find, link or create the user for a LinkedIn sign-in (ADR 0011).

    known LinkedIn id        -> log in
    new email                -> create user + identity
    existing email, verified -> link identity to that user
    existing email, not      -> refuse (else anyone could take over the account)
    """
    identity = await repository.get_identity(
        session, AuthProvider.LINKEDIN.value, account.provider_user_id
    )
    if identity is not None:
        await repository.touch_identity_login(session, identity)
        return identity.user

    if not account.email:
        raise UnauthorizedError("LinkedIn did not provide an email address for this account")

    normalised_email = account.email.strip().lower()
    existing_user = await repository.get_by_email(session, normalised_email)

    if existing_user is None:
        return await repository.create_user_with_identity(
            session,
            email=normalised_email,
            full_name=account.full_name or normalised_email,
            avatar_url=account.avatar_url,
            is_email_verified=account.email_verified,
            provider=AuthProvider.LINKEDIN.value,
            provider_user_id=account.provider_user_id,
            provider_email=account.email,
        )

    if not account.email_verified:
        raise ConflictError(
            "An account with this email already exists. Sign in with your password instead."
        )

    await repository.attach_identity(
        session,
        existing_user,
        provider=AuthProvider.LINKEDIN.value,
        provider_user_id=account.provider_user_id,
        provider_email=account.email,
    )
    return existing_user


async def add_user_role(session: AsyncSession, user: User, role: str) -> User:
    """Add a role (a LinkedIn sign-up's first one). Already held is a no-op."""
    if role in user.roles:
        return user
    return await repository.add_role(session, user, role)


# --- Password change - Module 1.8 -------------------------------------------


async def change_password(
    session: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
    *,
    persistent: bool = True,
) -> IssuedSession:
    """Change the password, sign out every session (the refresh tokens are ended
    in the same commit), and start a new one for this browser.

    A wrong current password is 400, not 401 - a 401 would trigger a token refresh.
    """
    if user.password is None:
        raise BadRequestError(
            "Your account doesn't have a password yet. Use 'Forgot password' to set one."
        )
    if not verify_password(current_password, user.password):
        raise BadRequestError("Your current password is incorrect.")
    if verify_password(new_password, user.password):
        raise BadRequestError("Choose a new password that's different from your current one.")

    await repository.set_password(session, user, hash_password(new_password), datetime.now(UTC))
    return await create_session(session, user, persistent=persistent)


# --- Password reset - Module 1.12 -------------------------------------------

RESET_TOKEN_TTL = timedelta(minutes=30)
# One link per minute per account, so the form can't flood an inbox.
RESET_REQUEST_COOLDOWN = timedelta(seconds=60)

_INVALID_RESET_TOKEN = "This reset link is invalid or has expired. Request a new one."  # noqa: S105 -- a user-facing message, not a secret


def _hash_reset_token(token: str) -> str:
    """Plain SHA-256 is enough: the token is 256 random bits."""
    return hashlib.sha256(token.encode()).hexdigest()


async def request_password_reset(session: AsyncSession, email: str, sender: EmailSender) -> None:
    """Email a reset link if an active account has this address.

    Never raises - any error would reveal whether the account exists.
    """
    user = await repository.get_by_email(session, email.strip().lower())
    if user is None or not user.is_active:
        return

    now = datetime.now(UTC)
    latest = await repository.get_latest_reset_token(session, user.id)
    if latest is not None and now - latest.created_at < RESET_REQUEST_COOLDOWN:
        return

    # A new link replaces any earlier one still waiting to be used.
    await repository.expire_unused_reset_tokens(session, user.id, now)
    token = secrets.token_urlsafe(32)
    row = await repository.create_reset_token(
        session, user.id, _hash_reset_token(token), now + RESET_TOKEN_TTL
    )

    link = f"{get_settings().frontend_url}/reset-password?token={token}"
    minutes = int(RESET_TOKEN_TTL.total_seconds() // 60)
    message = compose(
        subject="Reset your PATRON password",
        heading="Reset your password",
        lines=[
            "Someone asked to reset the password for your PATRON account.",
            f"Choose a new one with the button below. The link expires in {minutes} minutes.",
        ],
        button=("Choose a new password", link),
        footer="If it wasn't you, ignore this email - your password stays the same.",
    )
    try:
        await sender.send(
            to=user.email, subject=message.subject, body=message.text, html=message.html
        )
    except EmailDeliveryError:
        # Undelivered - drop it so the cooldown doesn't block a retry.
        logger.exception("Password reset email could not be sent for user %s", user.id)
        await repository.delete_reset_token(session, row)


async def confirm_password_reset(session: AsyncSession, token: str, new_password: str) -> None:
    """Set a new password from a reset link and sign out everywhere.

    Every bad token is the same 400. Also lets a LinkedIn-only user set a password.
    """
    row = await repository.get_reset_token_by_hash(session, _hash_reset_token(token))
    now = datetime.now(UTC)
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise BadRequestError(_INVALID_RESET_TOKEN)

    user = await repository.get_by_id(session, row.user_id)
    if user is None or not user.is_active:
        raise BadRequestError(_INVALID_RESET_TOKEN)

    await repository.reset_password(session, user, row, hash_password(new_password), now)
