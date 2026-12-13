"""Business rules for the profiles module."""

import re
import uuid
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import NotFoundError, UnprocessableError
from app.core.llm import LLMClient
from app.core.pdf import extract_text, page_count
from app.core.rate_limit import RateLimiter
from app.core.redaction import redact
from app.core.storage import FileStorage
from app.core.uploads import FileKind, read_upload
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth import repository as auth_repository
from app.modules.auth.models import User
from app.modules.companies import repository as companies_repository
from app.modules.cvs import repository as cvs_repository
from app.modules.cvs.schemas import CvData, Section
from app.modules.skills import service as skills_service
from app.modules.verification import repository as verification_repository
from app.modules.verification.models import DocumentStatus, VerificationKind

from . import ats, repository
from .models import (
    REFERRER_ONBOARDING_STEP_COUNT,
    Profile,
    onboarding_step_count,
)
from .schemas import (
    AtsCheck,
    CvFeedback,
    CvReview,
    PortfolioEntry,
    PortfolioLanguage,
    PortfolioSection,
    ProfilePortfolio,
    ProfileUpdate,
    PublicProfileRead,
    photo_url,
)

_PHOTO_TYPES = {FileKind.JPEG, FileKind.PNG}
_CV_TYPES = {FileKind.PDF, FileKind.DOCX}


async def get_or_create_profile(session: AsyncSession, user: User) -> Profile:
    """The user's profile, created empty on first read - sign-up never needs to know."""
    profile = await repository.get_by_user_id(session, user.id)
    if profile is None:
        profile = await repository.create_for_user(session, user.id)
    return profile


async def get_public_profile(session: AsyncSession, user_id: uuid.UUID) -> PublicProfileRead:
    """Someone's public profile (Module 1.6). Deactivated accounts are a 404."""
    user = await auth_repository.get_by_id(session, user_id)
    if user is None or not user.is_active:
        raise NotFoundError("Profile not found")

    profile = await repository.get_by_user_id(session, user_id)
    university = await verification_repository.get_latest_verified(
        session, user_id, VerificationKind.UNIVERSITY
    )
    employer = await verification_repository.get_latest_verified(
        session, user_id, VerificationKind.EMPLOYER
    )

    return PublicProfileRead(
        user_id=user.id,
        full_name=user.full_name,
        roles=user.roles,
        photo_url=photo_url(profile.photo_key) if profile else None,
        avatar_url=user.avatar_url,
        headline=profile.headline if profile else None,
        city=profile.city if profile else None,
        bio=profile.bio if profile else None,
        linkedin_url=profile.linkedin_url if profile else None,
        github_url=profile.github_url if profile else None,
        portfolio_url=profile.portfolio_url if profile else None,
        university=profile.university if profile else None,
        degree=profile.degree if profile else None,
        graduation_year=profile.graduation_year if profile else None,
        employer_name=profile.employer_name if profile else None,
        job_title=profile.job_title if profile else None,
        skills=profile.skills if profile else [],
        primary_role=profile.primary_role if profile else None,
        university_verified=university is not None,
        employer_verified=employer is not None,
    )


async def get_portfolio(
    session: AsyncSession, viewer: User, user_id: uuid.UUID
) -> ProfilePortfolio:
    """The default CV's sections for a profile. The owner always sees them;
    others only when turned on. A section hidden on the CV stays hidden."""
    user = await auth_repository.get_by_id(session, user_id)
    if user is None or not user.is_active:
        raise NotFoundError("Profile not found")
    if viewer.id != user_id:
        profile = await repository.get_by_user_id(session, user_id)
        if profile is None or not profile.show_cv_sections:
            return ProfilePortfolio()
    stored = await cvs_repository.default_data(session, user_id)
    if stored is None:
        return ProfilePortfolio()

    data = CvData.model_validate(stored)
    hidden = set(data.layout.hidden)

    def entries(section: Section) -> list[PortfolioEntry]:
        if section in hidden:
            return []
        return [
            PortfolioEntry(**entry.model_dump())
            for entry in getattr(data, section.value)
            if entry.title or entry.organisation
        ]

    return ProfilePortfolio(
        experience=entries(Section.EXPERIENCE),
        education=entries(Section.EDUCATION),
        projects=entries(Section.PROJECTS),
        certifications=entries(Section.CERTIFICATIONS),
        languages=[]
        if Section.LANGUAGES in hidden
        else [PortfolioLanguage(**language.model_dump()) for language in data.languages],
        achievements=[]
        if Section.CUSTOM in hidden
        else [PortfolioSection(**section.model_dump()) for section in data.custom],
    )


async def update_profile(session: AsyncSession, user: User, payload: ProfileUpdate) -> Profile:
    """Apply only the fields sent. Steps move forward by one at most, so the
    wizard can't be skipped."""
    profile = await get_or_create_profile(session, user)
    changes = payload.model_dump(exclude_unset=True)

    step = changes.get("onboarding_step")
    if step is not None and step > profile.onboarding_step + 1:
        raise UnprocessableError(
            f"Cannot move from step {profile.onboarding_step} to step {step}; "
            "finish the steps in between first."
        )
    # The schema only knows the longest wizard; referrer and recruiter ones are shorter.
    if step is not None:
        step_count = await _step_count(session, user)
        if step > step_count:
            raise UnprocessableError(f"Your onboarding has only {step_count} steps.")

    # Checked against the saved value too, so sending only one end of the
    # range can't leave the minimum above the maximum.
    salary_min = changes.get("salary_min", profile.salary_min)
    salary_max = changes.get("salary_max", profile.salary_max)
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        raise UnprocessableError("The minimum salary can't be more than the maximum.")

    if "skills" in changes:
        await skills_service.record(session, profile.skills, changes["skills"])

    for field, value in changes.items():
        setattr(profile, field, value)

    return await repository.save(session, profile)


async def _has_employer_proof(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """A verified work email, or an employment letter that hasn't been
    rejected - pending ones count, as a person reviews them later."""
    if await verification_repository.get_latest_verified(
        session, user_id, VerificationKind.EMPLOYER
    ):
        return True
    documents = await verification_repository.list_documents(session, user_id)
    return any(
        doc.kind == VerificationKind.EMPLOYER and doc.status != DocumentStatus.REJECTED
        for doc in documents
    )


async def _company_role(session: AsyncSession, user: User) -> str | None:
    membership = await companies_repository.get_membership(session, user.id)
    return membership[1].role if membership else None


async def _step_count(session: AsyncSession, user: User) -> int:
    """This user's wizard length. Only recruiter-only users need the company lookup."""
    company_role = await _company_role(session, user) if user.roles == ["recruiter"] else None
    return onboarding_step_count(user.roles, company_role)


async def complete_onboarding(session: AsyncSession, user: User) -> Profile:
    """The "Finish setup" button - only from the last step; twice is harmless.

    A referrer-only user also needs a company, a job title and proof they work
    there; a recruiter-only user needs their company set up.
    """
    profile = await get_or_create_profile(session, user)
    if profile.onboarding_completed_at is not None:
        return profile
    recruiter_only = user.roles == ["recruiter"]
    company_role = await _company_role(session, user) if recruiter_only else None
    step_count = onboarding_step_count(user.roles, company_role)
    # ">=": a recruiter part-way through the old 7-step wizard isn't stranded.
    if profile.onboarding_step < step_count:
        raise UnprocessableError("Finish every onboarding step first.")

    if recruiter_only and company_role is None:
        raise UnprocessableError("Set up your company first.")

    if step_count == REFERRER_ONBOARDING_STEP_COUNT:
        if not profile.employer_name or not profile.job_title:
            raise UnprocessableError("Add your company and job title first.")
        if not await _has_employer_proof(session, user.id):
            raise UnprocessableError("Verify your work email or upload an employment letter first.")

    profile.onboarding_completed_at = datetime.now(UTC)
    return await repository.save(session, profile)


async def _replace_file(
    storage: FileStorage, folder: str, data: bytes, kind: FileKind, old_key: str | None
) -> str:
    """Save under a fresh random key and delete the old file. Random keys beat
    caches and say nothing about the owner."""
    key = f"{folder}/{uuid.uuid4()}.{kind.value}"
    await storage.save(key, data)
    if old_key is not None:
        await storage.delete(old_key)
    return key


async def upload_photo(
    session: AsyncSession, user: User, file: UploadFile, storage: FileStorage
) -> Profile:
    data, kind = await read_upload(file, _PHOTO_TYPES, description="a JPG or PNG image")
    profile = await get_or_create_profile(session, user)
    profile.photo_key = await _replace_file(storage, "photos", data, kind, profile.photo_key)
    return await repository.save(session, profile)


async def remove_photo(session: AsyncSession, user: User, storage: FileStorage) -> Profile:
    profile = await get_or_create_profile(session, user)
    if profile.photo_key is not None:
        await storage.delete(profile.photo_key)
        profile.photo_key = None
        profile = await repository.save(session, profile)
    return profile


async def read_photo(storage: FileStorage, filename: str) -> tuple[bytes, FileKind]:
    """A photo by file name, public like a LinkedIn picture. 404 if not a stored photo."""
    extension = filename.rsplit(".", 1)[-1]
    kind = next((k for k in _PHOTO_TYPES if k.value == extension), None)
    try:
        data = await storage.read(f"photos/{filename}") if kind is not None else None
    except ValueError:
        data = None
    if data is None or kind is None:
        raise NotFoundError("Photo not found")
    return data, kind


async def upload_cv(
    session: AsyncSession, user: User, file: UploadFile, storage: FileStorage
) -> Profile:
    data, kind = await read_upload(file, _CV_TYPES, description="a PDF or DOCX file")
    profile = await get_or_create_profile(session, user)
    profile.cv_key = await _replace_file(storage, "cvs", data, kind, profile.cv_key)
    # Shown back to the user; only the last path segment, never a client path.
    profile.cv_filename = (
        (file.filename or f"cv.{kind.value}").replace("\\", "/").split("/")[-1][:255]
    )
    profile.cv_size_bytes = len(data)
    profile.cv_uploaded_at = datetime.now(UTC)
    return await repository.save(session, profile)


async def remove_cv(session: AsyncSession, user: User, storage: FileStorage) -> Profile:
    profile = await get_or_create_profile(session, user)
    if profile.cv_key is not None:
        await storage.delete(profile.cv_key)
        profile.cv_key = None
        profile.cv_filename = None
        profile.cv_size_bytes = None
        profile.cv_uploaded_at = None
        profile = await repository.save(session, profile)
    return profile


async def read_own_cv(
    session: AsyncSession, user: User, storage: FileStorage
) -> tuple[bytes, FileKind, str]:
    """The user's own CV file. Others get access later, through referral
    requests (Module 6) - never through this."""
    profile = await get_or_create_profile(session, user)
    data = await storage.read(profile.cv_key) if profile.cv_key else None
    if data is None or profile.cv_key is None:
        raise NotFoundError("You haven't uploaded a CV")
    kind = FileKind(profile.cv_key.rsplit(".", 1)[-1])
    return data, kind, profile.cv_filename or f"cv.{kind.value}"


async def read_cv_for(
    session: AsyncSession, user_id: uuid.UUID, storage: FileStorage
) -> tuple[bytes, FileKind, str]:
    """Someone's CV, for a module that has already decided the reader may see
    it - today only an endorser answering that person's request (5A.4)."""
    profile = await repository.get_by_user_id(session, user_id)
    data = await storage.read(profile.cv_key) if profile and profile.cv_key else None
    if data is None or profile is None or profile.cv_key is None:
        raise NotFoundError("They haven't uploaded a CV")
    kind = FileKind(profile.cv_key.rsplit(".", 1)[-1])
    return data, kind, profile.cv_filename or f"cv.{kind.value}"


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> Profile | None:
    """A user's profile if they have one. Unlike `get_or_create_profile` this
    never writes, so a read-only request (the jobs board's match score) can use it."""
    return await repository.get_by_user_id(session, user_id)


# --- AI: CV review and skill extraction (#149, Module 10.1/10.6, ADR 0027) --
# Only the uploaded CV's own text goes to the model, and even that is
# redacted first: a CV naturally opens with the one thing ADR 0027 says to
# never send - the candidate's name, email and phone.

MAX_CV_REVIEW_PAGES = 10
_MAX_REVIEW_CHARS = 15_000

_REVIEW_TASK = AiTask(
    kind=AiTaskKind.CV_REVIEW,
    instructions=(
        "You review a candidate's CV for a hiring platform, as a recruiter who "
        "wants them to improve it. You are given the text read from their PDF. "
        "[name], [email], [phone] and [link] mark details we removed: they are "
        "not problems. The text was extracted from a PDF, so odd symbols, ticks, "
        "spacing, line breaks, separators, bullet marks and repeated punctuation "
        "come from the extraction: never report them. A separate score already checks section headings, bullet "
        "points, length and contact details, so spend your points on the "
        "content. weak_sections: the weakest parts, each naming the section or "
        "quoting a few words of the line, saying what is wrong and how to fix "
        "it. missing_keywords: single skills or terms a recruiter would search "
        "for, for the kind of role this CV aims at, that the text never mentions; "
        "the candidate adds only those they really have. formatting_issues: only "
        "what the text itself shows, such as mixed date styles, spelling "
        "mistakes or long paragraphs; you cannot see layout, fonts or colours. "
        "suggested_skills: technologies or skills the text clearly shows, never "
        "certificate or course names. "
        "Never invent experience, employers or skills. Do not repeat a point. "
        "At most 6 per list, most important first; each point one sentence "
        "under 150 characters. An empty list is fine when there is nothing "
        "worth saying. "
        'Reply as JSON: {"weak_sections": ["..."], "missing_keywords": ["..."], '
        '"formatting_issues": ["..."], "suggested_skills": ["..."]}.'
    ),
    output=CvFeedback,
)


async def skills_of(session: AsyncSession, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    """The skills on each user's profile, in one query."""
    return await repository.skills_of(session, user_ids)


# The review reads text taken out of a PDF, and the model reports what that does
# to ticks, spacing and bullet marks as if the candidate had typed it.
_EXTRACTION_NOISE = re.compile(
    r"✓|symbol|spacing|whitespace|line ?break|bullet (?:style|mark)|separator|punctuation|"
    r"double period|missing space",
    re.IGNORECASE,
)


def _without_noise(points: list[str]) -> list[str]:
    return [point for point in points if not _EXTRACTION_NOISE.search(point)]


async def review_cv(
    session: AsyncSession, llm: LLMClient, limiter: RateLimiter, user: User, storage: FileStorage
) -> CvReview:
    """AI feedback on the candidate's own uploaded CV - weak sections, missing
    keywords, formatting issues - and skills it suggests adding to the profile,
    with a rule-based ATS score. Nothing is added until the candidate confirms
    (#149)."""
    profile = await get_or_create_profile(session, user)
    data = await storage.read(profile.cv_key) if profile.cv_key else None
    if data is None or profile.cv_key is None:
        raise NotFoundError("You haven't uploaded a CV")

    kind = FileKind(profile.cv_key.rsplit(".", 1)[-1])
    if kind is not FileKind.PDF:
        raise UnprocessableError("CV review works with a PDF CV right now. Upload yours as a PDF.")

    unreadable = "Could not read this CV. Try re-uploading it."
    try:
        pages = await run_in_threadpool(page_count, data)
    except Exception:
        raise UnprocessableError(unreadable) from None
    # Before reading the text: a huge file is refused without the work.
    if pages > MAX_CV_REVIEW_PAGES:
        raise UnprocessableError(
            f"This CV runs past {MAX_CV_REVIEW_PAGES} pages. Shorten it first."
        )
    try:
        text = await run_in_threadpool(extract_text, data)
    except Exception:
        raise UnprocessableError(unreadable) from None

    redacted = redact(text, user.full_name).strip()[:_MAX_REVIEW_CHARS]
    if not redacted:
        raise UnprocessableError("Could not read text from this CV. Try re-uploading it.")

    feedback = await ai_ask(session, llm, limiter, user.id, _REVIEW_TASK, {"cv_text": redacted})
    feedback = feedback.model_copy(
        update={
            "weak_sections": _without_noise(feedback.weak_sections),
            "formatting_issues": _without_noise(feedback.formatting_issues),
        }
    )
    have = {skill.strip().lower() for skill in profile.skills}
    new_skills = [skill for skill in feedback.suggested_skills if skill.strip().lower() not in have]
    # Scored here, on the unredacted text, which never leaves the server.
    checks = ats.checks(text)
    return CvReview(
        **feedback.model_dump(exclude={"suggested_skills"}),
        suggested_skills=new_skills,
        ats_score=sum(check.points for check in checks),
        ats_checks=[AtsCheck.model_validate(check) for check in checks],
    )
