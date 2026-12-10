"""Database queries for auth - no business decisions here."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import PasswordResetToken, RefreshToken, User, UserIdentity, UserRoleAssignment
from .schemas import RegisterRequest


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    """Look up a user by email. Caller is responsible for lowercasing first -
    though User.email is normalised on assignment regardless, so a query
    against an already-lowercase value is what actually matches."""
    stmt = select(User).where(User.email == email)
    return await session.scalar(stmt)


async def get_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.get(User, user_id)


async def create_user(session: AsyncSession, payload: RegisterRequest, password_hash: str) -> User:
    """Insert a new user row with the role picked at sign-up. Assumes the
    duplicate-email check already ran - that decision belongs to the service,
    not here."""
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password=password_hash,
        role_assignments=[UserRoleAssignment(role=payload.role.value)],
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def get_identity(
    session: AsyncSession, provider: str, provider_user_id: str
) -> UserIdentity | None:
    """Look up a provider identity - the only way a returning provider sign-in
    is matched (never by email, which a person can change at the provider)."""
    stmt = (
        select(UserIdentity)
        .where(
            UserIdentity.provider == provider,
            UserIdentity.provider_user_id == provider_user_id,
        )
        .options(selectinload(UserIdentity.user))
    )
    return await session.scalar(stmt)


async def touch_identity_login(session: AsyncSession, identity: UserIdentity) -> None:
    """Record that this identity was just used to sign in."""
    identity.last_login_at = datetime.now(UTC)
    await session.commit()


async def create_user_with_identity(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    avatar_url: str | None,
    is_email_verified: bool,
    provider: str,
    provider_user_id: str,
    provider_email: str | None,
) -> User:
    """First-time sign-in through a provider: no password and no roles yet -
    the user picks a role next, through POST /auth/role (see models.py)."""
    user = User(
        email=email,
        full_name=full_name,
        avatar_url=avatar_url,
        is_email_verified=is_email_verified,
        password=None,
    )
    session.add(user)
    await session.flush()  # assigns user.id, needed for the identity row below

    identity = UserIdentity(
        user_id=user.id,
        provider=provider,
        provider_user_id=provider_user_id,
        provider_email=provider_email,
    )
    session.add(identity)
    await session.commit()
    await session.refresh(user)
    return user


async def attach_identity(
    session: AsyncSession,
    user: User,
    *,
    provider: str,
    provider_user_id: str,
    provider_email: str | None,
) -> None:
    """Link a new provider identity to an existing account - the verified-
    email-match case in the account-linking rule (service.py)."""
    identity = UserIdentity(
        user_id=user.id,
        provider=provider,
        provider_user_id=provider_user_id,
        provider_email=provider_email,
    )
    session.add(identity)
    await session.commit()


async def add_role(session: AsyncSession, user: User, role: str) -> User:
    """Give a user one more role. Assumes they don't hold it yet - checking
    that is the service's decision."""
    user.role_assignments.append(UserRoleAssignment(role=role))
    await session.commit()
    await session.refresh(user)
    return user


async def get_latest_reset_token(
    session: AsyncSession, user_id: uuid.UUID
) -> PasswordResetToken | None:
    """The most recently issued reset link for this user, used or not."""
    stmt = (
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user_id)
        .order_by(PasswordResetToken.created_at.desc(), PasswordResetToken.id.desc())
        .limit(1)
    )
    return await session.scalar(stmt)


async def get_reset_token_by_hash(
    session: AsyncSession, token_hash: str
) -> PasswordResetToken | None:
    stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    return await session.scalar(stmt)


async def expire_unused_reset_tokens(
    session: AsyncSession, user_id: uuid.UUID, now: datetime
) -> None:
    """Mark every still-unused link for this user as used. Does not commit -
    the caller commits it together with the new token."""
    stmt = (
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    await session.execute(stmt)


async def create_reset_token(
    session: AsyncSession, user_id: uuid.UUID, token_hash: str, expires_at: datetime
) -> PasswordResetToken:
    row = PasswordResetToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def delete_reset_token(session: AsyncSession, row: PasswordResetToken) -> None:
    await session.delete(row)
    await session.commit()


async def set_password(
    session: AsyncSession, user: User, password_hash: str, now: datetime
) -> None:
    """Store a new password and record when it changed - which is what makes
    every token issued before `now` stop working."""
    user.password = password_hash
    user.password_changed_at = now
    # Every sign-in ends with the same commit, so there is no moment when the
    # old password is gone but a stolen session still works.
    await _revoke_user_tokens(session, user.id, now)
    await session.commit()


async def reset_password(
    session: AsyncSession, user: User, row: PasswordResetToken, password_hash: str, now: datetime
) -> None:
    """Set the new password, record when it changed, and use up the token -
    in one commit, so a crash can never leave the token reusable after the
    password changed."""
    user.password = password_hash
    user.password_changed_at = now
    row.used_at = now
    await _revoke_user_tokens(session, user.id, now)
    await session.commit()


# --- Refresh tokens (ADR 0034) ------------------------------------------------


async def get_refresh_token(
    session: AsyncSession, token_hash: str, *, lock: bool = False
) -> RefreshToken | None:
    """The row for this hash. `lock` holds it until the commit, so two requests
    with the same token are handled one after the other."""
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    if lock:
        stmt = stmt.with_for_update()
    return await session.scalar(stmt)


async def add_refresh_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    token_hash: str,
    persistent: bool,
    expires_at: datetime,
    now: datetime,
    replaces: RefreshToken | None = None,
) -> None:
    """Store a new token and mark the one it replaces, in one commit. This user's
    expired tokens go too, so the table does not grow without end."""
    await session.execute(
        delete(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.expires_at <= now)
    )
    if replaces is not None:
        replaces.rotated_at = now
    session.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            persistent=persistent,
            expires_at=expires_at,
        )
    )
    await session.commit()


async def revoke_family(session: AsyncSession, family_id: uuid.UUID, now: datetime) -> None:
    """End one sign-in: every token that came from it."""
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await session.commit()


async def revoke_all_refresh_tokens(
    session: AsyncSession, user_id: uuid.UUID, now: datetime
) -> None:
    """Sign out everywhere."""
    await _revoke_user_tokens(session, user_id, now)
    await session.commit()


async def _revoke_user_tokens(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> None:
    """Without committing: a password change does it in the same commit."""
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
