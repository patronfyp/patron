"""Limits on how often one person or IP can try something (ADR 0021).

Each limit is a counter in Redis that lives for one window: the first attempt
creates it with an expiry, later attempts add to it, and when it expires the
person starts again from zero.

If Redis is down, an ordinary limit lets the request through and logs a
warning (fail open), so a cache outage never locks everyone out. A `strict`
limit refuses with 503 instead (ADR 0033): it guards passwords, or an action
that sends email or stores files for someone, and without it anyone could
run that action without end. With no REDIS_URL at all, limits are off on
purpose (development and tests), and production refuses to start that way.
"""

import hashlib
import logging
import math
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError, TooManyRequestsError
from app.core.redis import get_redis

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Limit:
    """At most `max_attempts` per `window`, counted separately per `scope`.

    `strict`: refuse (503) when Redis can't be reached, instead of allowing it.
    """

    scope: str
    max_attempts: int
    window: timedelta
    strict: bool = False


# Wrong passwords for one account. Loose per IP, since a campus or office shares one.
LOGIN_PER_EMAIL = Limit("login-email", 5, timedelta(minutes=15), strict=True)
LOGIN_PER_IP = Limit("login-ip", 30, timedelta(minutes=15), strict=True)
REGISTER_PER_IP = Limit("register-ip", 5, timedelta(hours=1), strict=True)
PASSWORD_RESET_PER_EMAIL = Limit("reset-email", 3, timedelta(hours=1), strict=True)
PASSWORD_RESET_PER_IP = Limit("reset-ip", 20, timedelta(hours=1), strict=True)
# Guessing a reset token, which is long and random - this only stops floods.
PASSWORD_RESET_CONFIRM_PER_IP = Limit("reset-confirm-ip", 10, timedelta(minutes=15), strict=True)
# Each code locks after 5 wrong tries; this caps how many new codes, and so guesses.
VERIFICATION_SEND_PER_USER = Limit("code-send-user", 10, timedelta(hours=1), strict=True)
# Stops one account spamming connection requests.
CONNECTION_REQUESTS_PER_USER = Limit("connect-user", 50, timedelta(days=1))
# Plenty for typing in a search box (one request per pause); stops scraping
# the member list.
PEOPLE_SEARCH_PER_USER = Limit("search-user", 60, timedelta(minutes=1))
# Every jobs-board page, filtered or not: plenty for browsing, stops scraping.
JOB_SEARCH_PER_USER = Limit("job-search-user", 60, timedelta(minutes=1))
# Recommendation requests one candidate can send (Module 5): enough to ask
# several people for several jobs, not enough to spam a whole network.
RECOMMENDATION_REQUESTS_PER_USER = Limit("rec-request-user", 20, timedelta(days=1))
# People one user can recommend unasked (5B): the same reasoning.
RECOMMENDATIONS_OFFERED_PER_USER = Limit("rec-offer-user", 20, timedelta(days=1))
# The same for employee referrals (Module 6); the referrer's own monthly limit
# is a separate rule in the service.
REFERRAL_REQUESTS_PER_USER = Limit("ref-request-user", 20, timedelta(days=1))
REFERRALS_OFFERED_PER_USER = Limit("ref-offer-user", 20, timedelta(days=1))
# Each change tells two people, so flipping an answer back and forth is capped.
COMPANY_ANSWERS_PER_USER = Limit("company-answer-user", 100, timedelta(hours=1))
# Each CV review reads the whole PDF, even when the answer is cached.
CV_REVIEWS_PER_USER = Limit("cv-review-user", 20, timedelta(hours=1))
# Calls that reach the AI model (cached answers don't count): enough for real
# use, keeps one account from spending the whole Groq quota (ADR 0027).
AI_PER_USER = Limit("ai-user", 30, timedelta(hours=1))
# Saves from the CV editor. It saves after a pause in typing, so this is far
# above real use and only stops a script (ADR 0030).
CV_SAVES_PER_USER = Limit("cv-save-user", 120, timedelta(minutes=1))
# One search per pause in typing in a skills box; stops scraping the list.
SKILL_SEARCH_PER_USER = Limit("skill-search-user", 120, timedelta(minutes=1))
# PDFs are rendered on the server, which costs CPU (ADR 0030).
CV_PDFS_PER_USER = Limit("cv-pdf-user", 20, timedelta(hours=1))
# The ATS report renders the same PDF, and is asked for again after each save
# while its panel is open.
CV_CHECKS_PER_USER = Limit("cv-check-user", 300, timedelta(hours=1))

# --- What had no limit (#220, ADR 0033) ---
# Each invite emails someone outside the company: a team is a handful of people.
COMPANY_INVITES_PER_USER = Limit("invite-user", 20, timedelta(days=1), strict=True)
# ...and one address must not be mail-bombed by several accounts.
COMPANY_INVITES_PER_ADDRESS = Limit("invite-address", 3, timedelta(days=1), strict=True)
# Guessing an invite link, which is long and random - this only stops floods.
INVITE_TOKEN_PER_IP = Limit("invite-token-ip", 30, timedelta(minutes=15))
# Setting up a company is a one-off; making several is how fake ones are made.
COMPANY_CREATES_PER_USER = Limit("company-create-user", 3, timedelta(days=1), strict=True)
# Real postings are a few a day.
JOB_CREATES_PER_USER = Limit("job-create-user", 30, timedelta(days=1))
JOB_PUBLISHES_PER_USER = Limit("job-publish-user", 30, timedelta(days=1))
# Photo, CV, company logo and verification documents together. Each is up to
# 5 MB and kept on disk, so this caps what one account can store in an hour.
UPLOADS_PER_USER = Limit("upload-user", 30, timedelta(hours=1), strict=True)
# Onboarding saves one step at a time and the edit page saves once: far above real use.
PROFILE_UPDATES_PER_USER = Limit("profile-update-user", 100, timedelta(hours=1))
# The current password must be right. With a stolen access token this is the
# way to guess it, so it is limited like a login.
PASSWORD_CHANGE_PER_USER = Limit("password-change-user", 5, timedelta(minutes=15), strict=True)
# Deleting an account asks for the password again, so with a stolen access token
# this is another way to guess it: limited like a login.
ACCOUNT_DELETE_PER_USER = Limit("account-delete-user", 5, timedelta(minutes=15), strict=True)
# The export reads a dozen tables; a person needs it once in a while.
DATA_EXPORTS_PER_USER = Limit("data-export-user", 3, timedelta(hours=1))
# A browser refreshes about every 15 minutes, and a campus shares one IP.
REFRESH_PER_IP = Limit("refresh-ip", 120, timedelta(minutes=15))
# Every other change a signed-in user makes (accept, decline, mark read,
# withdraw, ...), so a new endpoint is never left unlimited. Above the busiest
# real one, CV auto-save (120 a minute); it only stops a script hammering.
WRITES_PER_USER = Limit("write-user", 300, timedelta(minutes=1))


def client_ip(request: Request) -> str:
    """The caller's IP. Behind a proxy this needs uvicorn's --proxy-headers (#114)."""
    return request.client.host if request.client else "unknown"


def _wait_text(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} seconds"
    minutes = math.ceil(seconds / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


class RateLimiter:
    """Counts attempts in Redis. With no Redis (`None`) every check passes."""

    def __init__(self, redis: Redis | None) -> None:
        self._redis = redis

    @staticmethod
    def _key(limit: Limit, identity: str) -> str:
        # Hashed, so Redis never holds an email or IP in plain text.
        digest = hashlib.sha256(identity.strip().lower().encode()).hexdigest()[:32]
        return f"rl:{limit.scope}:{digest}"

    @staticmethod
    def _unavailable(limit: Limit) -> None:
        """Redis can't be reached: refuse a strict limit, let the rest through."""
        if limit.strict:
            logger.error("Rate limiting unavailable, refusing", extra={"scope": limit.scope})
            raise ServiceUnavailableError("Please try again in a moment.")
        logger.warning("Rate limiting skipped: Redis unavailable", extra={"scope": limit.scope})

    def _refuse(self, seconds_left: int) -> TooManyRequestsError:
        seconds_left = max(seconds_left, 1)
        return TooManyRequestsError(
            f"Too many attempts. Try again in {_wait_text(seconds_left)}.",
            retry_after=seconds_left,
        )

    async def hit(self, limit: Limit, identity: str) -> None:
        """Count one attempt; raise 429 once there are more than allowed."""
        if self._redis is None:
            return
        key = self._key(limit, identity)
        try:
            # One round trip, all or nothing: add one, start the window if this is
            # the first attempt (NX), and read how long the window has left.
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, int(limit.window.total_seconds()), nx=True)
                pipe.ttl(key)
                count, _, seconds_left = await pipe.execute()
        except RedisError:
            self._unavailable(limit)
            return
        if count > limit.max_attempts:
            raise self._refuse(seconds_left)

    async def check(self, limit: Limit, identity: str) -> None:
        """Raise 429 if the limit is already used up, without counting this one."""
        if self._redis is None:
            return
        key = self._key(limit, identity)
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.get(key)
                pipe.ttl(key)
                count, seconds_left = await pipe.execute()
        except RedisError:
            self._unavailable(limit)
            return
        if count is not None and int(count) >= limit.max_attempts:
            raise self._refuse(seconds_left)

    async def clear(self, limit: Limit, identity: str) -> None:
        """Start over, e.g. after a successful login."""
        if self._redis is None:
            return
        try:
            await self._redis.delete(self._key(limit, identity))
        except RedisError:
            logger.warning(
                "Rate limit not cleared: Redis unavailable", extra={"scope": limit.scope}
            )


def get_rate_limiter() -> RateLimiter:
    """FastAPI dependency. No REDIS_URL means no limits (tests swap in a fake)."""
    return RateLimiter(get_redis() if get_settings().redis_url else None)
