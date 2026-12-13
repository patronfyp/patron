"""Request/response shapes for jobs. Clients never set the company, status,
dates or author - status changes go through publish / close / reopen."""

import uuid
from datetime import datetime
from typing import Literal, NoReturn

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.modules.companies.schemas import logo_url
from app.modules.profiles.models import WorkMode

from . import text_rules
from .models import JobLevel, JobType

# Monthly PKR - catches a typo with three extra zeros, as on profiles.
MAX_SALARY = 10_000_000
# A range whose top is more than this many times its bottom gets a warning, not a refusal.
WIDE_SALARY_FACTOR = 3
_MAX_OPENINGS = 50
_MAX_DESCRIPTION = 10_000
_MAX_REQUIREMENTS = 5_000
_MAX_SKILLS = 20
# A posting says what the job is; a one-liner isn't one.
MIN_DESCRIPTION = 50

# Publish: open for this many days, 7 to 90 (default 30).
DEFAULT_OPEN_DAYS = 30
MIN_OPEN_DAYS = 7
MAX_OPEN_DAYS = 90

# What the company sees; "expired" is an open job past its date.
DisplayStatus = Literal["draft", "open", "closed", "expired"]


def _clean_skills(skills: list[str] | None) -> list[str] | None:
    """Trimmed, no empties, no case-insensitive repeats, order kept."""
    if skills is None:
        return None
    seen: set[str] = set()
    result = []
    for skill in skills:
        cleaned = skill.strip()
        if cleaned and cleaned.lower() not in seen:
            if len(cleaned) > 50:
                raise ValueError("A skill can be at most 50 characters")
            seen.add(cleaned.lower())
            result.append(cleaned)
    if len(result) > _MAX_SKILLS:
        raise ValueError(f"At most {_MAX_SKILLS} skills")
    return result


def _refuse(code: str, message: str) -> NoReturn:
    """A field error whose message is exactly `message`, with no "Value error," in front."""
    raise PydanticCustomError(code, message)


def _posting_text(value: str, field: str) -> str:
    """Text for the title, location, description or requirements: no contact details."""
    if problem := text_rules.contact_problem(value, field):
        _refuse("contact_details", problem)
    if field == "title" and (problem := text_rules.title_style_problem(value)):
        _refuse("title_style", problem)
    return value


def _strip_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class _JobFields(BaseModel):
    """The posting fields a draft may leave out (all optional)."""

    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, max_length=_MAX_DESCRIPTION)
    requirements: str | None = Field(default=None, max_length=_MAX_REQUIREMENTS)
    job_type: JobType | None = None
    level: JobLevel | None = None
    skills: list[str] | None = Field(default=None, max_length=_MAX_SKILLS * 2)

    @field_validator("description", "requirements")
    @classmethod
    def _text(cls, value: str | None, info: ValidationInfo) -> str | None:
        cleaned = _strip_text(value)
        return _posting_text(cleaned, info.field_name) if cleaned else cleaned

    @field_validator("skills")
    @classmethod
    def _skills(cls, value: list[str] | None) -> list[str] | None:
        return _clean_skills(value)


class JobCreate(_JobFields):
    """POST /companies/me/jobs - a draft role (Hiring step, Figma 67:1170)."""

    title: str = Field(min_length=1, max_length=150)
    location: str = Field(min_length=1, max_length=100)
    work_mode: WorkMode
    salary_min: int | None = Field(default=None, ge=1, le=MAX_SALARY)
    salary_max: int | None = Field(default=None, ge=1, le=MAX_SALARY)
    openings: int = Field(default=1, ge=1, le=_MAX_OPENINGS)
    # A referral for this job earns the referrer a bonus (ADR 0032).
    referral_bonus: bool = False

    @field_validator("title", "location")
    @classmethod
    def _strip(cls, value: str, info: ValidationInfo) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field is required")
        return _posting_text(cleaned, info.field_name)

    @model_validator(mode="after")
    def _salary_range(self) -> "JobCreate":
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("The minimum salary can't be more than the maximum.")
        return self


class JobUpdate(_JobFields):
    """PATCH /companies/me/jobs/{id}. Only fields sent change; null clears an
    optional field. While a job is open, what publishing needs can't be cleared."""

    title: str | None = Field(default=None, min_length=1, max_length=150)
    location: str | None = Field(default=None, min_length=1, max_length=100)
    work_mode: WorkMode | None = None
    salary_min: int | None = Field(default=None, ge=1, le=MAX_SALARY)
    salary_max: int | None = Field(default=None, ge=1, le=MAX_SALARY)
    openings: int | None = Field(default=None, ge=1, le=_MAX_OPENINGS)
    referral_bonus: bool | None = None

    @field_validator("title", "location")
    @classmethod
    def _rules(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field is required")
        return _posting_text(cleaned, info.field_name)


class JobPublish(BaseModel):
    """POST /companies/me/jobs/{id}/publish (and /reopen)."""

    model_config = ConfigDict(extra="forbid")

    open_days: int = Field(default=DEFAULT_OPEN_DAYS, ge=MIN_OPEN_DAYS, le=MAX_OPEN_DAYS)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    location: str
    work_mode: WorkMode
    salary_min: int | None
    salary_max: int | None
    openings: int
    referral_bonus: bool
    description: str | None
    requirements: str | None
    job_type: JobType | None
    level: JobLevel | None
    skills: list[str]
    published_at: datetime | None
    expires_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    # Submitted recommendations (#147). Filled by the list and by one job's
    # own GET; 0 in the answer to a write, where it isn't looked up.
    recommendation_count: int = 0
    # The stored status; the `status` the API returns also says "expired".
    status_stored: str = Field(validation_alias="status", exclude=True)
    is_expired: bool = Field(exclude=True)

    @computed_field
    @property
    def status(self) -> DisplayStatus:
        return "expired" if self.is_expired else self.status_stored

    @computed_field
    @property
    def warnings(self) -> list[str]:
        """Things worth a second look that do not stop the job being saved."""
        wide = (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max > WIDE_SALARY_FACTOR * self.salary_min
        )
        if not wide:
            return []
        return [
            f"The salary range is unusually wide: the maximum is more than {WIDE_SALARY_FACTOR} "
            "times the minimum. Candidates trust a narrower range more."
        ]


class JobPage(BaseModel):
    """One page of the company's jobs, and how many match in all."""

    items: list[JobRead]
    total: int


# --- The jobs board (#130, ADR 0026): what any signed-in user sees. ---

# A page of the board; search results are capped the same way.
BOARD_PAGE_SIZE = 20
MAX_BOARD_PAGE = 50
# Filters a request may send; more is a mistake or a scrape.
MAX_FILTER_SKILLS = 10


class CompanyBrief(BaseModel):
    """The company on a job card - no members, no settings."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    domain: str
    logo_key: str | None = Field(exclude=True)

    @computed_field
    @property
    def logo_url(self) -> str | None:
        return logo_url(self.logo_key)


class JobCard(BaseModel):
    """A job on the board: enough for a card, without the long text."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    location: str
    work_mode: WorkMode
    job_type: JobType | None
    level: JobLevel | None
    salary_min: int | None
    salary_max: int | None
    openings: int
    referral_bonus: bool
    skills: list[str]
    published_at: datetime | None
    expires_at: datetime | None
    company: CompanyBrief
    # Whether the signed-in user saved it.
    saved: bool
    # How well it fits the signed-in user, 0-100 (ADR 0029). None when there is
    # nothing honest to say: they have no skills, or the job lists none.
    match: int | None = None
    status_stored: str = Field(validation_alias="status", exclude=True)
    is_expired: bool = Field(exclude=True)

    @computed_field
    @property
    def status(self) -> DisplayStatus:
        """Always "open" on the board; a saved or own-company job may not be."""
        return "expired" if self.is_expired else self.status_stored


class JobDetail(JobCard):
    """GET /jobs/{id} - the card plus the full posting."""

    description: str | None
    requirements: str | None


class JobCardPage(BaseModel):
    items: list[JobCard]
    total: int


class JobSearch(BaseModel):
    """The board's search and filters, all optional and combinable."""

    q: str | None = None
    # One company's open jobs, for its public page (#133).
    company_id: uuid.UUID | None = None
    location: str | None = None
    # Each list: a job matches any value in it; empty means no filter.
    work_modes: list[WorkMode] = []
    job_types: list[JobType] = []
    levels: list[JobLevel] = []
    salary_min: int | None = None
    salary_max: int | None = None
    # Lowercased; a job matches if it has any of them.
    skills: list[str] = []


# --- "Write with AI" (#141, Module 10.5) ------------------------------------

_MAX_AI_NOTES = 1000


class JobDescriptionDraftRequest(BaseModel):
    """What the recruiter has typed so far - the AI's only input."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    level: JobLevel | None = None
    job_type: JobType | None = None
    work_mode: WorkMode | None = None
    skills: list[str] = Field(default_factory=list, max_length=_MAX_SKILLS * 2)
    # Anything else the recruiter wants the draft to cover.
    notes: str | None = Field(default=None, max_length=_MAX_AI_NOTES)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Enter a job title")
        return cleaned

    @field_validator("notes")
    @classmethod
    def _notes(cls, value: str | None) -> str | None:
        return _strip_text(value)

    @field_validator("skills")
    @classmethod
    def _skills(cls, value: list[str]) -> list[str]:
        return _clean_skills(value) or []


class JobDescriptionDraft(BaseModel):
    """The AI's draft - edited by the recruiter before anything is saved."""

    description: str
    requirements: str


# --- Match score (#142, Module 10.2, ADR 0029) --------------------------------

_MAX_EXPLAINED = 3


class MatchExplanation(BaseModel):
    """The AI's words about a score: also the shape the model must answer in."""

    summary: str = Field(min_length=1)
    strengths: list[str] = []
    gaps: list[str] = []

    @field_validator("strengths", "gaps")
    @classmethod
    def _few(cls, values: list[str]) -> list[str]:
        """A short list: blanks dropped, and the first few kept."""
        return [value.strip() for value in values if value.strip()][:_MAX_EXPLAINED]


class JobMatch(BaseModel):
    """GET /jobs/{id}/match: the score, the skills behind it, and why."""

    score: int | None
    matched_skills: list[str]
    missing_skills: list[str]
    # None when there is no score, or the AI is unavailable right now.
    explanation: MatchExplanation | None


class SalaryGuide(BaseModel):
    """What open jobs like this one pay. No range until there are enough."""

    count: int
    low: int | None
    high: int | None
    # False when too few jobs of that level were found, so all levels were used.
    same_level: bool


class SalaryEstimateRequest(BaseModel):
    """The job to price: what it is and where."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=150)
    location: str = Field(default="", max_length=100)
    level: JobLevel | None = None
    job_type: JobType | None = None
    work_mode: WorkMode | None = None
    skills: list[str] = Field(default_factory=list, max_length=_MAX_SKILLS * 2)


class MarketSalary(BaseModel):
    """The AI's estimate of the market, monthly PKR. Not from live data."""

    low: int
    high: int
    note: str


class SalaryEstimate(BaseModel):
    # Null when the AI is unavailable or its answer made no sense.
    market: MarketSalary | None
    # What our own open jobs like this pay, to compare with.
    ours: SalaryGuide
