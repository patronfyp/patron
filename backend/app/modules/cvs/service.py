"""Rules for CVs (Module 2, ADR 0030): up to 5 per user, one default, owner
only, and saves that name the version they started from. STANDARDS.md §2.3."""

import logging
import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.core.pdf import PdfRenderError, page_count, render_pdf
from app.core.rate_limit import CV_PDFS_PER_USER, CV_SAVES_PER_USER, RateLimiter
from app.modules.auth.models import User
from app.modules.endorsements import service as endorsements
from app.modules.profiles import repository as profiles_repository

from . import repository
from .marks import prefilled, work_out_marks
from .models import Cv
from .pdf import cv_html
from .schemas import (
    MAX_CVS_PER_USER,
    MAX_PDF_PAGES,
    CvCreate,
    CvData,
    CvList,
    CvRead,
    CvSave,
    CvSummary,
    CvUpdate,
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
    try:
        pdf = await run_in_threadpool(render_pdf, cv_html(cv))
    except PdfRenderError:
        logger.exception("CV PDF failed to render", extra={"cv_id": str(cv_id)})
        raise ServiceUnavailableError("We couldn't make the PDF just now. Try again.") from None
    if await run_in_threadpool(page_count, pdf) > MAX_PDF_PAGES:
        raise UnprocessableError(
            f"This CV runs past {MAX_PDF_PAGES} pages. Shorten it, or try the Compact template."
        )
    return _file_name(cv.name), pdf
