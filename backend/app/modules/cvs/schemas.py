"""Request and response shapes for CVs (Module 2, ADR 0030). `CvData` is the
whole content of a CV: every field is typed and capped, and unknown fields are
refused, so nothing the user types can claim to be verified."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.endorsements.schemas import ReceivedRecommendation
from app.modules.profiles.schemas import AtsCheck

from .models import CvTemplate

MAX_CVS_PER_USER = 5
MAX_DATA_BYTES = 100_000
MAX_ENTRIES = 20
MAX_BULLETS = 12
MAX_RECOMMENDATIONS = 5
MAX_PDF_PAGES = 3


def _text(max_length: int) -> type[str]:
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=max_length)]


Short = _text(120)
Bullet = _text(300)
# "2024" or "2024-03".
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}(-(0[1-9]|1[0-2]))?$")]


class Section(StrEnum):
    """The parts of a CV, in the default order."""

    SUMMARY = "summary"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    SKILLS = "skills"
    PROJECTS = "projects"
    CERTIFICATIONS = "certifications"
    LANGUAGES = "languages"
    CUSTOM = "custom"
    RECOMMENDATIONS = "recommendations"


class _Strict(BaseModel):
    # An unknown field, `verified` for one, is a 422 rather than silently kept.
    model_config = ConfigDict(extra="forbid")


class Basics(_Strict):
    full_name: _text(100) = ""
    headline: Short = ""
    city: _text(100) = ""
    email: _text(254) = ""
    phone: _text(30) = ""
    links: Annotated[list[_text(200)], Field(max_length=5)] = []


class Entry(_Strict):
    """A job, a degree, a project or a certificate: `title` at `organisation`."""

    title: _text(150) = ""
    organisation: _text(200) = ""
    location: _text(100) = ""
    start: Month | None = None
    end: Month | None = None
    current: bool = False
    bullets: Annotated[list[Bullet], Field(max_length=MAX_BULLETS)] = []


class Language(_Strict):
    name: _text(40)
    level: _text(40) = ""


class CustomSection(_Strict):
    heading: _text(60)
    bullets: Annotated[list[Bullet], Field(max_length=MAX_BULLETS)] = []


Entries = Annotated[list[Entry], Field(max_length=MAX_ENTRIES)]


class Layout(_Strict):
    """Which sections show, and in what order."""

    order: list[Section] = list(Section)
    hidden: list[Section] = []

    @model_validator(mode="after")
    def _each_section_once(self) -> Self:
        if len(set(self.order)) != len(self.order) or len(set(self.hidden)) != len(self.hidden):
            raise ValueError("A section can appear only once")
        return self


class CvData(_Strict):
    basics: Basics = Basics()
    summary: _text(1000) = ""
    experience: Entries = []
    education: Entries = []
    skills: Annotated[list[_text(40)], Field(max_length=50)] = []
    projects: Entries = []
    certifications: Entries = []
    languages: Annotated[list[Language], Field(max_length=10)] = []
    custom: Annotated[list[CustomSection], Field(max_length=5)] = []
    # Recommendations the candidate chose to show, by id. Never their text: the
    # server loads the text on every read, so a withdrawn one disappears
    # (ADR 0030, decision 7).
    recommendations: Annotated[list[uuid.UUID], Field(max_length=MAX_RECOMMENDATIONS)] = []
    layout: Layout = Layout()

    @field_validator("recommendations")
    @classmethod
    def _each_recommendation_once(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(value)) != len(value):
            raise ValueError("A recommendation can appear only once")
        return value

    @model_validator(mode="after")
    def _small_enough(self) -> Self:
        if len(self.model_dump_json().encode()) > MAX_DATA_BYTES:
            raise ValueError("This CV is too long to save")
        return self


class CvCreate(_Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    template: CvTemplate = CvTemplate.CLASSIC
    # Start from the profile (name, contact, education, work, skills), or blank.
    prefill: bool = True


class CvSave(_Strict):
    """The whole content, and the version it started from."""

    version: int = Field(ge=1)
    data: CvData


class CvUpdate(_Strict):
    """Name, template or default. Content is saved with `CvSave`."""

    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None
    ) = None
    template: CvTemplate | None = None
    is_default: bool | None = None

    @field_validator("is_default")
    @classmethod
    def _only_set_never_unset(cls, value: bool | None) -> bool | None:
        # Unsetting would leave no default; making another CV the default does it.
        if value is False:
            raise ValueError("Make another CV the default instead")
        return value

    @model_validator(mode="after")
    def _something_to_change(self) -> Self:
        if self.name is None and self.template is None and self.is_default is None:
            raise ValueError("Nothing to change")
        return self


class CvSummary(BaseModel):
    """A CV in the list: no content, so the list stays small."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    template: CvTemplate
    is_default: bool
    version: int
    updated_at: datetime


class EntryMark(BaseModel):
    """A verified mark on one entry, and what proves it: the domain of an email
    the user confirmed, such as `lums.edu.pk`."""

    domain: str


class CvMarks(BaseModel):
    """Worked out by the server on every read, never stored with the content
    (ADR 0030, decision 6). One item per entry, in the same order; null for an
    entry without a mark."""

    education: list[EntryMark | None] = []
    experience: list[EntryMark | None] = []


class CvRead(CvSummary):
    data: CvData
    marks: CvMarks = CvMarks()
    # The chosen recommendations that are still submitted, in the chosen order.
    recommendations: list[ReceivedRecommendation] = []
    created_at: datetime


class ImproveRequest(_Strict):
    """Text from the editor to rewrite: the summary, or one bullet."""

    part: Literal["summary", "bullet"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]

    @model_validator(mode="after")
    def _fits_the_part(self) -> Self:
        if self.part == "bullet" and len(self.text) > 300:
            raise ValueError("A bullet is at most 300 characters")
        return self


class SummaryRewrite(BaseModel):
    """The AI's rewrite of a summary. Its caps are the CV's own, so an answer
    always fits the field it is for."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class BulletRewrite(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class TailorRequest(_Strict):
    job_id: uuid.UUID


class TailorAdvice(BaseModel):
    """What the AI suggests changing for one job."""

    summary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
    skills_to_add: Annotated[list[_text(40)], Field(max_length=10)] = []
    suggestions: Annotated[list[Bullet], Field(max_length=5)] = []


class CvTailoring(BaseModel):
    """How well this CV fits the job, and what to change (#171). The score is
    worked out without AI (ADR 0029), from the CV's skills."""

    match: int | None
    matched_skills: list[str]
    missing_skills: list[str]
    # The AI's part. Null when the AI is unavailable: the score still stands.
    # Its skills_to_add are only skills the job lists that the CV lacks.
    advice: TailorAdvice | None


class CvList(BaseModel):
    items: list[CvSummary]


class CvAtsReport(BaseModel):
    """How a hiring system would read this CV: fixed rules on the text of the
    very PDF the user downloads. No AI."""

    score: int
    checks: list[AtsCheck]
    pages: int
    words: int


class WriteAnswer(_Strict):
    """The person's answer to a question "Write with AI" asked."""

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class CvWriteRequest(_Strict):
    answers: Annotated[list[WriteAnswer], Field(max_length=5)] = []


class CvWriteEntry(BaseModel):
    """New bullets for one job or project, next to the ones it has."""

    section: Literal["experience", "projects"]
    index: int
    title: str
    before: list[str]
    after: list[str]


class CvWriteResult(BaseModel):
    """A suggestion only: nothing is saved until the user takes it."""

    summary: str | None
    entries: list[CvWriteEntry]
    questions: list[str]


class CvBuildRequest(_Strict):
    """What the person has done, in their own words."""

    notes: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=2000)]


class CvBuildResult(BaseModel):
    """A CV drafted from those words. A suggestion only: nothing is saved."""

    summary: str | None
    experience: list[Entry]
    projects: list[Entry]
    skills: list[str]
