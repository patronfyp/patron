"""Rules for CVs (Module 2, ADR 0030): up to 5 per user, one default, owner
only, and saves that name the version they started from. STANDARDS.md §2.3."""

import json
import logging
import re
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import (
    AiUnavailableError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.core.llm import LLMClient
from app.core.pdf import PdfRenderError, extract_text, page_count, render_pdf
from app.core.rate_limit import (
    CV_CHECKS_PER_USER,
    CV_PDFS_PER_USER,
    CV_SAVES_PER_USER,
    RateLimiter,
)
from app.core.redaction import redact
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth.models import User
from app.modules.endorsements import service as endorsements
from app.modules.jobs import matching
from app.modules.jobs import service as jobs
from app.modules.profiles import repository as profiles_repository

from . import ai_write, ats_checks, repository
from .experience import years_of_experience
from .marks import prefilled, work_out_marks
from .models import Cv
from .pdf import cv_html
from .schemas import (
    MAX_CVS_PER_USER,
    MAX_PDF_PAGES,
    BulletRewrite,
    CvAtsReport,
    CvBuildRequest,
    CvBuildResult,
    CvCreate,
    CvData,
    CvList,
    CvRead,
    CvSave,
    CvSummary,
    CvTailoring,
    CvUpdate,
    CvWriteRequest,
    CvWriteResult,
    ImproveRequest,
    SummaryRewrite,
    TailorAdvice,
    TailorRequest,
)

_NOT_FOUND = "CV not found"

logger = logging.getLogger(__name__)


async def _owned(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> Cv:
    """The user's CV, or a 404: someone else's looks exactly like a missing one."""
    cv = await repository.get_for_user(session, user_id, cv_id)
    if cv is None:
        raise NotFoundError(_NOT_FOUND)
    return cv


async def _read(session: AsyncSession, user_id: uuid.UUID, cv: Cv) -> CvRead:
    """The CV as the API returns it, with its verified marks worked out now."""
    read = CvRead.model_validate(cv)
    read.marks = await work_out_marks(session, user_id, read.data)
    read.recommendations = await endorsements.submitted_about(
        session, user_id, read.data.recommendations
    )
    return read


async def _make_room(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """Check the user is under the cap, holding their row so it stays true.
    Returns whether this will be their first CV."""
    await repository.lock_owner(session, user_id)
    count = await repository.count_for_user(session, user_id)
    if count >= MAX_CVS_PER_USER:
        raise UnprocessableError(
            f"You can keep up to {MAX_CVS_PER_USER} CVs. Delete one to make another."
        )
    return count == 0


async def list_cvs(session: AsyncSession, user_id: uuid.UUID) -> CvList:
    rows = await repository.list_for_user(session, user_id)
    return CvList(items=[CvSummary.model_validate(row, from_attributes=True) for row in rows])


async def get_cv(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> CvRead:
    return await _read(session, user_id, await _owned(session, user_id, cv_id))


async def create_cv(session: AsyncSession, user: User, payload: CvCreate) -> CvRead:
    """A new CV, started from the profile unless asked for a blank one. The
    first one a user makes is their default."""
    first = await _make_room(session, user.id)
    if payload.prefill:
        profile = await profiles_repository.get_by_user_id(session, user.id)
        data = prefilled(user, profile)
    else:
        data = CvData()
    cv = await repository.create(
        session,
        Cv(
            user_id=user.id,
            name=payload.name,
            template=payload.template,
            data=data.model_dump(mode="json"),
            is_default=first,
        ),
    )
    await session.commit()
    return await _read(session, user.id, cv)


async def duplicate_cv(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> CvRead:
    """A copy to adapt for another job. Never the default."""
    source = await _owned(session, user_id, cv_id)
    await _make_room(session, user_id)
    cv = await repository.create(
        session,
        Cv(
            user_id=user_id,
            name=f"{source.name[:53]} (copy)",
            template=source.template,
            data=source.data,
        ),
    )
    await session.commit()
    return await _read(session, user_id, cv)


async def save_cv(
    session: AsyncSession,
    limiter: RateLimiter,
    user_id: uuid.UUID,
    cv_id: uuid.UUID,
    payload: CvSave,
) -> CvRead:
    """Save the content if it is still at the version the editor started from.
    Otherwise 409 with the saved copy, so the editor can offer a choice."""
    await limiter.hit(CV_SAVES_PER_USER, str(user_id))
    saved = await repository.save_content(
        session,
        user_id,
        cv_id,
        version=payload.version,
        data=payload.data.model_dump(mode="json"),
    )
    if not saved:
        # Not the user's, or gone: 404. Otherwise the version is stale.
        current = await _read(session, user_id, await _owned(session, user_id, cv_id))
        error = ConflictError("This CV was changed somewhere else. Choose which copy to keep.")
        error.code = "cv_version_conflict"
        error.extra = {"current": current.model_dump(mode="json")}
        raise error
    await session.commit()
    return await _read(session, user_id, await _owned(session, user_id, cv_id))


async def update_cv(
    session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID, payload: CvUpdate
) -> CvRead:
    """Rename, change the template, or make this the default. These don't touch
    the content, so they don't change its version."""
    cv = await _owned(session, user_id, cv_id)
    if payload.name is not None:
        cv.name = payload.name
    if payload.template is not None:
        cv.template = payload.template
    if payload.is_default and not cv.is_default:
        await repository.clear_default(session, user_id)
        cv.is_default = True
    await session.commit()
    await session.refresh(cv)
    return await _read(session, user_id, cv)


async def delete_cv(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> None:
    """Delete one. If it was the default, the most recently edited other CV
    takes over, so a user with CVs always has a default."""
    cv = await _owned(session, user_id, cv_id)
    was_default = cv.is_default
    await repository.delete(session, cv)
    if was_default:
        heir = await repository.latest_other(session, user_id, cv_id)
        if heir is not None:
            heir.is_default = True
    await session.commit()


def _file_name(name: str) -> str:
    """A safe file name from the CV's name: letters, digits and dashes."""
    return (re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")[:60] or "cv") + ".pdf"


async def cv_pdf(
    session: AsyncSession, limiter: RateLimiter, user_id: uuid.UUID, cv_id: uuid.UUID
) -> tuple[str, bytes]:
    """The owner downloads their CV as a PDF."""
    await limiter.hit(CV_PDFS_PER_USER, str(user_id))
    return await pdf_of(session, user_id, cv_id)


async def pdf_of(session: AsyncSession, owner_id: uuid.UUID, cv_id: uuid.UUID) -> tuple[str, bytes]:
    """`owner_id`'s CV as a PDF, with its marks and recommendations as of now,
    and a file name for it. The caller has decided the reader may see it: the
    owner, or an endorser answering their request (#170). Rendered on a worker
    thread so the server keeps answering other requests meanwhile."""
    cv = await get_cv(session, owner_id, cv_id)
    pdf = await _render(cv)
    if await run_in_threadpool(page_count, pdf) > MAX_PDF_PAGES:
        raise UnprocessableError(
            f"This CV runs past {MAX_PDF_PAGES} pages. Shorten it, or try the Compact template."
        )
    return _file_name(cv.name), pdf


async def _render(cv: CvRead) -> bytes:
    """The CV as PDF bytes, on a worker thread; 503 if it cannot be made."""
    try:
        return await run_in_threadpool(render_pdf, cv_html(cv))
    except PdfRenderError:
        logger.exception("CV PDF failed to render", extra={"cv_id": str(cv.id)})
        raise ServiceUnavailableError("We couldn't make the PDF just now. Try again.") from None


async def ats_report(
    session: AsyncSession, limiter: RateLimiter, user_id: uuid.UUID, cv_id: uuid.UUID
) -> CvAtsReport:
    """Scores the saved CV with fixed rules on what is written in it
    (ats_checks.py). The PDF is made too, for its length and page count. A CV
    over the page limit is still reported, since that is when help is needed."""
    await limiter.hit(CV_CHECKS_PER_USER, str(user_id))
    cv = await get_cv(session, user_id, cv_id)
    pdf = await _render(cv)
    words = len((await run_in_threadpool(extract_text, pdf)).split())
    checks = ats_checks.checks(cv.data, words)
    return CvAtsReport(
        score=sum(check.points for check in checks),
        checks=checks,
        pages=await run_in_threadpool(page_count, pdf),
        words=words,
    )


# --- AI: improve a passage, tailor for a job (#171, ADR 0027, ADR 0030) -----
# The prompts live here, never in the browser. The model is sent the CV's
# content only: never the name, email, phone or links in its basics.

_REWRITE_RULES = (
    "Keep every fact as given: do not add employers, numbers, dates, tools or "
    "results that are not in the text. Use plain words and active verbs, no "
    "buzzwords, no first person pronouns at the start."
)

_SUMMARY_TASK = AiTask(
    kind=AiTaskKind.CV_IMPROVE,
    instructions=(
        "You improve the professional summary at the top of a CV. Rewrite the "
        "given summary in two to four sentences, under 600 characters, so it is "
        "clear and specific. Use the headline for context only. "
        f"{_REWRITE_RULES} "
        'Reply as JSON: {"text": "..."}.'
    ),
    output=SummaryRewrite,
)

_BULLET_TASK = AiTask(
    kind=AiTaskKind.CV_IMPROVE,
    instructions=(
        "You improve one bullet point from the experience section of a CV. "
        "Rewrite it as one line under 200 characters that starts with a past-tense "
        "verb naming the work itself and says what was done and, if the text gives "
        "it, the result. Never start with 'Helped', 'Assisted', 'Worked', "
        "'Participated' or 'Was responsible', and never claim more than the text "
        "does: being responsible for something is not managing or leading it. "
        f"{_REWRITE_RULES} "
        'Reply as JSON: {"text": "..."}.'
    ),
    output=BulletRewrite,
)

_TAILOR_TASK = AiTask(
    kind=AiTaskKind.CV_TAILOR,
    instructions=(
        "You help a job seeker adapt their CV to one job. Given the job and the "
        "CV's headline, summary, skills, experience and education, write: a "
        "summary for this job to put on the CV itself (two to four sentences, "
        "under 600 characters, using only facts from the CV, written as a CV "
        "summary: no 'you' and no 'I', and no rating of them such as 'strong' or "
        "'suitable for'); the skills the job lists that the CV "
        "does not, if the CV's experience shows them; and up to five "
        "suggestions, the most useful first. Each suggestion is one sentence "
        "under 250 characters that names where to change (the summary, the "
        "skills, or an experience or project entry by its title), says what to "
        "bring forward, reword or cut, and which job requirement it answers. "
        "No general advice that would fit any CV. Only suggest rewording, "
        "reordering or cutting what the CV already says; never suggest adding an "
        "activity, habit or result it does not show. If the job needs something "
        "the CV does not show, say only that, as 'The job asks for X, which your CV "
        "does not show.' Never invent experience, employers, numbers or skills. Only the "
        "suggestions speak to them, as 'you'. "
        'Reply as JSON: {"summary": "...", "skills_to_add": ["..."], '
        '"suggestions": ["..."]}.'
    ),
    output=TailorAdvice,
)

# A CV can be 100 KB; a prompt needs far less. Enough to describe a career.
_PROMPT_ENTRIES = 6
_PROMPT_BULLETS = 6
_MAX_POSTING_CHARS = 2000


def _cv_for_prompt(data: CvData) -> dict:
    """The CV's content for a prompt: no name, email, phone or links."""

    def entries(items: list) -> list[dict]:
        return [
            {
                "title": entry.title,
                "organisation": entry.organisation,
                "bullets": entry.bullets[:_PROMPT_BULLETS],
            }
            for entry in items[:_PROMPT_ENTRIES]
        ]

    return {
        "headline": data.basics.headline,
        "summary": data.summary,
        "skills": data.skills,
        "experience": entries(data.experience),
        "projects": entries(data.projects),
        "education": [entry.title for entry in data.education[:_PROMPT_ENTRIES]],
    }


async def improve_text(
    session: AsyncSession,
    llm: LLMClient,
    limiter: RateLimiter,
    user_id: uuid.UUID,
    cv_id: uuid.UUID,
    payload: ImproveRequest,
) -> SummaryRewrite | BulletRewrite:
    """A rewrite of the summary or one bullet. Nothing is saved: the editor
    shows it, and the user decides."""
    cv = await _owned(session, user_id, cv_id)
    headline = CvData.model_validate(cv.data).basics.headline
    task = _SUMMARY_TASK if payload.part == "summary" else _BULLET_TASK
    return await ai_ask(
        session, llm, limiter, user_id, task, {"headline": headline, "text": payload.text}
    )


async def write_cv(
    session: AsyncSession,
    llm: LLMClient,
    limiter: RateLimiter,
    user: User,
    cv_id: uuid.UUID,
    payload: CvWriteRequest,
) -> CvWriteResult:
    """A summary and better bullets for the whole CV at once, and questions for
    what only the person knows. Nothing is saved; see ai_write.py for what is
    thrown away before it reaches them."""
    data = CvData.model_validate((await _owned(session, user.id, cv_id)).data)
    facts = _without_names(ai_write.facts(data, payload.answers), user.full_name)
    draft = await ai_ask(session, llm, limiter, user.id, ai_write.TASK, facts)
    return ai_write.check(data, payload.answers, draft, json.dumps(facts, ensure_ascii=False))


def _without_names(value, full_name: str):
    """Redacts every string in `value`: free text can hold a name, email or
    phone number, which the model is never given (ADR 0027)."""
    if isinstance(value, str):
        return redact(value, full_name) if value else value
    if isinstance(value, list):
        return [_without_names(item, full_name) for item in value]
    if isinstance(value, dict):
        return {key: _without_names(item, full_name) for key, item in value.items()}
    return value


async def build_cv(
    session: AsyncSession,
    llm: LLMClient,
    limiter: RateLimiter,
    user: User,
    cv_id: uuid.UUID,
    payload: CvBuildRequest,
) -> CvBuildResult:
    """CV content from a few lines the person wrote about themselves. Nothing is
    saved; see ai_write.check_build for what is dropped."""
    data = CvData.model_validate((await _owned(session, user.id, cv_id)).data)
    facts = _without_names(
        {
            "notes": payload.notes,
            "headline": data.basics.headline,
            "skills": data.skills,
            "education": [e.title for e in data.education],
        },
        user.full_name,
    )
    draft = await ai_ask(session, llm, limiter, user.id, ai_write.BUILD_TASK, facts)
    return ai_write.check_build(draft, json.dumps(facts, ensure_ascii=False))


async def tailor_cv(
    session: AsyncSession,
    llm: LLMClient,
    limiter: RateLimiter,
    user: User,
    cv_id: uuid.UUID,
    payload: TailorRequest,
) -> CvTailoring:
    """How this CV fits a job, and what to change. The score and the skills
    come from plain arithmetic and work without the AI; the AI's suggestions
    are checked against the job, so it can only suggest skills the job lists.
    With the AI down the score still comes back; over the AI limit is a 429."""
    cv = await _owned(session, user.id, cv_id)
    data = CvData.model_validate(cv.data)
    job = await jobs.job_for_user(session, user, payload.job_id)
    profile = await profiles_repository.get_by_user_id(session, user.id)
    years = years_of_experience(data, datetime.now(UTC).date())
    found = matching.match(job, matching.candidate_with_skills(profile, data.skills, years))

    try:
        advice = await ai_ask(
            session,
            llm,
            limiter,
            user.id,
            _TAILOR_TASK,
            {
                "job": {
                    "title": job.title,
                    "level": job.level,
                    "skills": job.skills,
                    "description": (job.description or "")[:_MAX_POSTING_CHARS],
                    "requirements": (job.requirements or "")[:_MAX_POSTING_CHARS],
                },
                "cv": _cv_for_prompt(data),
            },
        )
    except AiUnavailableError:
        advice = None
    if advice is not None:
        have = {skill.lower() for skill in data.skills}
        job_skills = {skill.lower(): skill for skill in job.skills}
        advice.skills_to_add = list(
            dict.fromkeys(
                job_skills[skill.lower()]
                for skill in advice.skills_to_add
                if skill.lower() in job_skills and skill.lower() not in have
            )
        )
    return CvTailoring(
        match=found.score if found else None,
        matched_skills=found.matched_skills if found else [],
        missing_skills=found.missing_skills if found else [],
        advice=advice,
    )
