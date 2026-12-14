"""Request/response shapes for profiles. Clients can set only ProfileUpdate's
fields - never ids, file keys or timestamps (STANDARDS.md §3.4)."""

import re
import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
)

from app.core.config import get_settings

from .models import (
    MONTHLY_REFERRAL_LIMITS,
    ONBOARDING_STEP_COUNT,
    DesiredRole,
    PrimaryRole,
    ReferralTeam,
    WorkMode,
)

# Graduation years outside 1950..(now + 8) are typos.
_MIN_GRADUATION_YEAR = 1950
_MAX_YEARS_AHEAD = 8

_MAX_SKILLS = 30
_MAX_LOCATIONS = 10
# Monthly PKR - catches a typo with three extra zeros.
_MAX_SALARY = 10_000_000

# After normalising: a + and 10-15 digits.
_PHONE_PATTERN = re.compile(r"^\+\d{10,15}$")
# linkedin.com/in/<slug>, with or without scheme and subdomain.
_GITHUB_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/?", re.IGNORECASE
)
# Each label ends at its dot, so there is only one way to read an address.
_WEB_PATTERN = re.compile(
    r"(?:https?://)?(?:[A-Za-z0-9-]{1,63}\.){1,8}[A-Za-z]{2,24}(?::\d{1,5})?(?:[/?#]\S*)?",
    re.IGNORECASE,
)
_LINKEDIN_PATTERN = re.compile(
    r"^(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/([A-Za-z0-9\-_%]{3,100})/?$",
    re.IGNORECASE,
)


def photo_url(photo_key: str | None) -> str | None:
    """The photo's API path (relative, so it works on any host), or None."""
    if photo_key is None:
        return None
    filename = photo_key.split("/", 1)[1]
    return f"{get_settings().api_v1_prefix}/profile/photos/{filename}"


def _text(max_length: int) -> type[str]:
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=max_length)]


class CvFeedback(BaseModel):
    """What the model says about the uploaded CV (#149), cached per CV (ADR 0027)."""

    weak_sections: Annotated[list[_text(200)], Field(max_length=10)] = []
    missing_keywords: Annotated[list[_text(50)], Field(max_length=10)] = []
    formatting_issues: Annotated[list[_text(200)], Field(max_length=10)] = []
    suggested_skills: Annotated[list[_text(50)], Field(max_length=10)] = []


class AtsCheck(BaseModel):
    """One rule behind the ATS score; `tip` only where points were lost."""

    model_config = ConfigDict(from_attributes=True)

    label: str
    points: int
    max_points: int
    tip: str | None


class CvReview(CvFeedback):
    """The feedback, with the score our own rules gave (see ats.py)."""

    ats_score: Annotated[int, Field(ge=0, le=100)]
    ats_checks: list[AtsCheck]


class CvRead(BaseModel):
    """The uploaded CV's details - never its contents or storage key."""

    filename: str
    size_bytes: int
    uploaded_at: datetime


class ProfileRead(BaseModel):
    """Returned by GET and PATCH /profile/me and the upload endpoints."""

    model_config = ConfigDict(from_attributes=True)

    headline: str | None
    city: str | None
    phone: str | None
    linkedin_url: str | None
    github_url: str | None
    portfolio_url: str | None
    bio: str | None
    show_cv_sections: bool
    # Read from the model, turned into `photo_url` below, never returned.
    photo_key: str | None = Field(exclude=True)

    university: str | None
    degree: str | None
    graduation_year: int | None
    employer_name: str | None

    cv_filename: str | None = Field(exclude=True)
    cv_size_bytes: int | None = Field(exclude=True)
    cv_uploaded_at: datetime | None = Field(exclude=True)

    skills: list[str]
    primary_role: PrimaryRole | None

    desired_roles: list[DesiredRole]
    work_mode: WorkMode | None
    preferred_locations: list[str]
    salary_min: int | None
    salary_max: int | None
    available_from: date | None
    open_to_referrers: bool

    job_title: str | None
    team: str | None
    referral_teams: list[ReferralTeam]
    monthly_referral_limit: int | None
    accept_alumni_requests: bool
    accept_any_verified_requests: bool

    onboarding_step: int
    onboarding_completed_at: datetime | None = Field(exclude=True)

    @computed_field
    @property
    def photo_url(self) -> str | None:
        return photo_url(self.photo_key)

    @computed_field
    @property
    def cv(self) -> CvRead | None:
        if self.cv_filename is None or self.cv_size_bytes is None or self.cv_uploaded_at is None:
            return None
        return CvRead(
            filename=self.cv_filename,
            size_bytes=self.cv_size_bytes,
            uploaded_at=self.cv_uploaded_at,
        )

    @computed_field
    @property
    def onboarding_completed(self) -> bool:
        return self.onboarding_completed_at is not None


class PublicProfileRead(BaseModel):
    """GET /profile/{user_id}: what any signed-in user may see.

    No phone, CV, salary, preferences or onboarding progress. Built field by
    field in the service, so a new private column can't leak.
    """

    user_id: uuid.UUID
    full_name: str
    roles: list[str]
    # Our uploaded photo (an API path), else None.
    photo_url: str | None
    # The LinkedIn picture (a full URL), used when there's no photo_url.
    avatar_url: str | None
    headline: str | None
    city: str | None
    bio: str | None
    linkedin_url: str | None
    github_url: str | None
    portfolio_url: str | None
    university: str | None
    degree: str | None
    graduation_year: int | None
    employer_name: str | None
    job_title: str | None
    skills: list[str]
    primary_role: PrimaryRole | None
    # The Verified Alumni / Verified Employee badges.
    university_verified: bool
    employer_verified: bool


def _dedupe(values: list[str]) -> list[str]:
    """Trim each value, drop empties and case-insensitive repeats, keep order."""
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = value.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


class PortfolioEntry(BaseModel):
    """A job, degree, project or certificate, as the CV has it."""

    title: str
    organisation: str
    location: str
    start: str | None
    end: str | None
    current: bool
    bullets: list[str]


class PortfolioLanguage(BaseModel):
    name: str
    level: str


class PortfolioSection(BaseModel):
    """A section the person named themselves, such as "Achievements"."""

    heading: str
    bullets: list[str]


class ProfilePortfolio(BaseModel):
    """GET /profile/{user_id}/portfolio: the default CV's sections. Never its
    contact details; empty for others unless the owner turned it on."""

    experience: list[PortfolioEntry] = []
    education: list[PortfolioEntry] = []
    projects: list[PortfolioEntry] = []
    certifications: list[PortfolioEntry] = []
    languages: list[PortfolioLanguage] = []
    achievements: list[PortfolioSection] = []


class ProfileUpdate(BaseModel):
    """PATCH /profile/me. Only fields sent change; null clears text, `[]` a list."""

    # A typo like `universty` fails loudly instead of being ignored.
    model_config = ConfigDict(extra="forbid")

    headline: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    linkedin_url: str | None = Field(default=None, max_length=255)
    github_url: str | None = Field(default=None, max_length=255)
    portfolio_url: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=280)
    show_cv_sections: bool = False

    university: str | None = Field(default=None, max_length=200)
    degree: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = None
    employer_name: str | None = Field(default=None, max_length=200)

    skills: list[str] = Field(default_factory=list, max_length=_MAX_SKILLS)
    primary_role: PrimaryRole | None = None

    desired_roles: list[DesiredRole] = Field(default_factory=list)
    work_mode: WorkMode | None = None
    preferred_locations: list[str] = Field(default_factory=list, max_length=_MAX_LOCATIONS)
    salary_min: int | None = Field(default=None, ge=0, le=_MAX_SALARY)
    salary_max: int | None = Field(default=None, ge=0, le=_MAX_SALARY)
    available_from: date | None = None
    open_to_referrers: bool = True

    job_title: str | None = Field(default=None, max_length=150)
    team: str | None = Field(default=None, max_length=100)
    referral_teams: list[ReferralTeam] = Field(default_factory=list)
    monthly_referral_limit: int | None = None
    accept_alumni_requests: bool = True
    accept_any_verified_requests: bool = False

    # Bounded by the longest wizard; the service checks this user's own.
    onboarding_step: int = Field(default=1, ge=1, le=ONBOARDING_STEP_COUNT)

    @field_validator(
        "headline", "city", "bio", "university", "degree", "employer_name", "job_title", "team"
    )
    @classmethod
    def _strip_text(cls, value: str | None) -> str | None:
        """Trim whitespace; a field that is only spaces counts as cleared."""
        if value is None:
            return None
        return value.strip() or None

    @field_validator("phone")
    @classmethod
    def _normalise_phone(cls, value: str | None) -> str | None:
        """Keep digits and a leading +; a local 03xx number becomes +923xx."""
        if value is None or not value.strip():
            return None
        digits = re.sub(r"\D", "", value)
        if value.strip().startswith("+"):
            phone = f"+{digits}"
        elif digits.startswith("0"):
            phone = f"+92{digits[1:]}"
        else:
            phone = f"+{digits}"
        if not _PHONE_PATTERN.fullmatch(phone):
            raise ValueError("Enter a phone number with its country code, e.g. +92 300 1234567")
        return phone

    @field_validator("linkedin_url")
    @classmethod
    def _normalise_linkedin(cls, value: str | None) -> str | None:
        """Accept any common way of writing a profile URL; store one form."""
        if value is None or not value.strip():
            return None
        match = _LINKEDIN_PATTERN.fullmatch(value.strip())
        if match is None:
            raise ValueError("Enter your LinkedIn profile URL, e.g. linkedin.com/in/your-name")
        return f"https://www.linkedin.com/in/{match.group(1)}"

    @field_validator("github_url")
    @classmethod
    def _normalise_github(cls, value: str | None) -> str | None:
        """A GitHub profile, not a repository; stored in one form."""
        if value is None or not value.strip():
            return None
        match = _GITHUB_PATTERN.fullmatch(value.strip())
        if match is None:
            raise ValueError("Enter your GitHub profile URL, e.g. github.com/your-name")
        return f"https://github.com/{match.group(1)}"

    @field_validator("portfolio_url")
    @classmethod
    def _normalise_portfolio(cls, value: str | None) -> str | None:
        """Any web address; other schemes are refused because it becomes a link."""
        if value is None or not value.strip():
            return None
        url = value.strip()
        if _WEB_PATTERN.fullmatch(url) is None:
            raise ValueError("Enter a web address, e.g. yourname.dev")
        if not url.lower().startswith(("http://", "https://")):
            url = f"https://{url}"
        if len(url) > 255:
            raise ValueError("This address is too long")
        return url

    @field_validator("graduation_year")
    @classmethod
    def _plausible_year(cls, value: int | None) -> int | None:
        if value is None:
            return None
        latest = datetime.now(UTC).year + _MAX_YEARS_AHEAD
        if not _MIN_GRADUATION_YEAR <= value <= latest:
            raise ValueError(f"graduation_year must be between {_MIN_GRADUATION_YEAR} and {latest}")
        return value

    @field_validator("skills")
    @classmethod
    def _clean_skills(cls, values: list[str]) -> list[str]:
        skills = _dedupe(values)
        if any(len(skill) > 50 for skill in skills):
            raise ValueError("A skill can be at most 50 characters")
        return skills

    @field_validator("preferred_locations")
    @classmethod
    def _clean_locations(cls, values: list[str]) -> list[str]:
        locations = _dedupe(values)
        if any(len(location) > 100 for location in locations):
            raise ValueError("A location can be at most 100 characters")
        return locations

    @field_validator("desired_roles")
    @classmethod
    def _unique_roles(cls, values: list[DesiredRole]) -> list[DesiredRole]:
        return list(dict.fromkeys(values))

    @field_validator("referral_teams")
    @classmethod
    def _unique_teams(cls, values: list[ReferralTeam]) -> list[ReferralTeam]:
        return list(dict.fromkeys(values))

    @field_validator("monthly_referral_limit")
    @classmethod
    def _known_limit(cls, value: int | None) -> int | None:
        """Only the design's choices; null means "No limit"."""
        if value is not None and value not in MONTHLY_REFERRAL_LIMITS:
            choices = ", ".join(str(limit) for limit in MONTHLY_REFERRAL_LIMITS)
            raise ValueError(f"monthly_referral_limit must be one of {choices}, or null")
        return value

    @field_validator("available_from")
    @classmethod
    def _first_of_month(cls, value: date | None) -> date | None:
        """The design asks for a month, not a day."""
        return value.replace(day=1) if value is not None else None


class AccountDeletion(BaseModel):
    """Proof that it is you, sent again with the request to delete the account:
    the password, or - for an account with no password (LinkedIn only) - your own
    email typed out."""

    model_config = ConfigDict(extra="forbid")

    password: str | None = Field(default=None, max_length=128)
    email: str | None = Field(default=None, max_length=255)
