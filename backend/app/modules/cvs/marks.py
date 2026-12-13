"""Verified marks and the profile prefill for a CV (#167, ADR 0030 decision 6).

A mark is only ever worked out here, from emails the user confirmed. The CV's
content has no field for it, so nothing typed into a CV can claim one.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.profiles import repository as profiles_repository
from app.modules.profiles.models import Profile
from app.modules.verification import repository as verification_repository
from app.modules.verification.models import VerificationKind
from app.modules.verification.service import UNIVERSITY_DOMAINS

from .schemas import MAX_ENTRIES, CvData, CvMarks, EntryMark


def _key(name: str) -> str:
    """Names compared ignoring case and repeated spaces."""
    return " ".join(name.split()).lower()


def _domain(email: str) -> str:
    return email.rsplit("@", 1)[1]


def _under(domain: str, allowed: str) -> bool:
    return domain == allowed or domain.endswith("." + allowed)


async def work_out_marks(session: AsyncSession, user_id: uuid.UUID, data: CvData) -> CvMarks:
    """Marks for each education and experience entry. Three queries, whatever
    the number of entries.

    - Education: the institution is one we know the email domain of, and the
      user confirmed an email on that domain. Writing another school's name
      gives no mark, even with a confirmed email elsewhere.
    - Experience: the organisation is the employer on the user's profile, and
      the user confirmed a work email. The mark names that email's domain, so a
      reader sees exactly what was proven.
    """
    university_domains = [
        _domain(email)
        for email in await verification_repository.list_verified_emails(
            session, user_id, VerificationKind.UNIVERSITY
        )
    ]
    work_domains = [
        _domain(email)
        for email in await verification_repository.list_verified_emails(
            session, user_id, VerificationKind.EMPLOYER
        )
    ]
    profile = await profiles_repository.get_by_user_id(session, user_id) if work_domains else None
    employer = _key(profile.employer_name or "") if profile else ""

    def education_mark(organisation: str) -> EntryMark | None:
        allowed = UNIVERSITY_DOMAINS.get(_key(organisation))
        if allowed is None:
            return None
        proof = next((d for d in university_domains if _under(d, allowed)), None)
        return EntryMark(domain=proof) if proof else None

    def experience_mark(organisation: str) -> EntryMark | None:
        if not work_domains or not employer or _key(organisation) != employer:
            return None
        return EntryMark(domain=work_domains[0])

    return CvMarks(
        education=[education_mark(entry.organisation) for entry in data.education],
        experience=[experience_mark(entry.organisation) for entry in data.experience],
    )


def prefilled(user: User, profile: Profile | None) -> CvData:
    """A new CV started from the profile. Anything too long for a CV field is
    left out rather than cut, so nothing half-written appears."""

    def fits(value: str | None, limit: int) -> str:
        value = (value or "").strip()
        return value if len(value) <= limit else ""

    data: dict = {
        "basics": {
            "full_name": fits(user.full_name, 100),
            "email": fits(user.email, 254),
        }
    }
    if profile is None:
        return CvData.model_validate(data)

    data["basics"] |= {
        "headline": fits(profile.headline, 120),
        "city": fits(profile.city, 100),
        "phone": fits(profile.phone, 30),
        "links": [
            link
            for url in (profile.linkedin_url, profile.github_url, profile.portfolio_url)
            if (link := fits(url, 200))
        ],
    }
    data["summary"] = fits(profile.bio, 1000)
    data["skills"] = [skill for skill in (profile.skills or []) if 0 < len(skill) <= 40][:50]
    if profile.university or profile.degree:
        data["education"] = [
            {
                "title": fits(profile.degree, 150),
                "organisation": fits(profile.university, 200),
                "end": str(profile.graduation_year) if profile.graduation_year else None,
            }
        ][:MAX_ENTRIES]
    if profile.employer_name or profile.job_title:
        data["experience"] = [
            {
                "title": fits(profile.job_title, 150),
                "organisation": fits(profile.employer_name, 200),
                "current": True,
            }
        ]
    return CvData.model_validate(data)
