"""Request and response shapes for recommendations (Module 5, ADR 0028)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.connections.models import ConnectionType
from app.modules.connections.schemas import PersonSummary
from app.modules.jobs.schemas import CompanyBrief

from .models import CompanyStatus

PAGE_SIZE = 20
MAX_PAGE_SIZE = 50

# The candidate's note (5A.2): optional, short.
MAX_NOTE = 1000
# A recommendation (5A.5): long enough to say something real.
MIN_RECOMMENDATION = 50
MAX_RECOMMENDATION = 3000
MAX_DECLINE_REASON = 500

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_NOTE)]
RecommendationText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=MIN_RECOMMENDATION, max_length=MAX_RECOMMENDATION
    ),
]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_DECLINE_REASON)]

# What the endorsement looks like to whoever is asking: "expired" is worked out
# from `expires_at`, not only stored.
DisplayStatus = Literal[
    "requested", "awaiting_consent", "submitted", "declined", "withdrawn", "expired"
]
Side = Literal["candidate", "endorser"]


# --- input ------------------------------------------------------------------


class RecommendationRequestCreate(BaseModel):
    """A candidate asks a connection to recommend them for an open job (5A.1, 5A.2)."""

    job_id: uuid.UUID
    endorser_id: uuid.UUID
    note: Note | None = None
    # One of the candidate's CVs from the CV Builder, for the endorser to read
    # (#170). Without one, the endorser reads the uploaded CV.
    cv_id: uuid.UUID | None = None


class RecommendationOffer(BaseModel):
    """Someone recommends a connection for an open job, unasked (5B.1, 5B.2).
    It waits for the candidate's consent before reaching the company."""

    job_id: uuid.UUID
    candidate_id: uuid.UUID
    recommendation: RecommendationText


class RecommendationSubmit(BaseModel):
    """The endorser's recommendation (5A.5)."""

    recommendation: RecommendationText


class RecommendationDecline(BaseModel):
    """Saying no - the endorser to a request (5A.6), or the candidate to being
    put forward (5B.4) - with an optional reason only they ever see."""

    reason: Reason | None = None


class RecommendationListParams(BaseModel):
    """`as`: my recommendations as the candidate, or the ones I'm asked to write."""

    side: Side = Field(alias="as")
    status: DisplayStatus | None = None
    limit: int = Field(PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    offset: int = Field(0, ge=0)


# --- output -----------------------------------------------------------------


class JobBrief(BaseModel):
    """The job a recommendation is for."""

    id: uuid.UUID
    title: str
    # The job's own displayed status: it can close after the recommendation.
    status: Literal["draft", "open", "closed", "expired"]
    company: CompanyBrief


class RecommendationRead(BaseModel):
    """One recommendation, as one of its two people sees it."""

    id: uuid.UUID
    initiated_by: Literal["candidate", "endorser"]
    status: DisplayStatus
    # Which side the signed-in user is on.
    my_side: Side
    job: JobBrief
    candidate: PersonSummary
    endorser: PersonSummary
    request_note: str | None
    # Whether the candidate attached a CV Builder CV to their request (#170).
    has_builder_cv: bool
    recommendation: str | None
    # Only ever filled for the person who declined.
    decline_reason: str | None
    # Referrals only (ADR 0032): the code to quote, once written, and whether
    # the job's referral bonus applies, once it reached the company.
    reference_code: str | None = None
    company_status: CompanyStatus | None = None
    bonus_eligible: bool | None = None
    # Whether the signed-in user withdrew it (the other side sees only "withdrawn").
    withdrawn_by_me: bool
    expires_at: datetime | None
    responded_at: datetime | None
    created_at: datetime


class RecommendationPage(BaseModel):
    items: list[RecommendationRead]
    total: int


class Referrer(PersonSummary):
    """A connection who can refer me, with how well they fit this job (Module
    10.9): `best_fit` for the best few, and the plain-words `reasons`."""

    best_fit: bool = False
    reasons: list[str] = Field(default_factory=list)


class ReferralOptions(BaseModel):
    """What I can do about referrals for one open job (6.2, 6.3)."""

    # Whether I can refer someone into this company: a verified work email on
    # its domain, and the company allows referrals.
    accepts_referrals: bool
    can_refer: bool
    # My connections who can refer me for it, the best fit first. At most 50.
    referrers: list[Referrer]


class RecommenderSuggestion(BaseModel):
    """One connection, as someone to ask for a recommendation (Module 10.8)."""

    person: PersonSummary
    # 0-100, only to order them: the screen shows the tag and the reasons.
    score: int
    best_fit: bool
    reasons: list[str]


class RecommenderSuggestionPage(BaseModel):
    """My connections, the likeliest recommenders first."""

    items: list[RecommenderSuggestion]
    total: int


class _ReasonLine(BaseModel):
    n: int
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class RecommenderReasonsDraft(BaseModel):
    """What the model must answer: one sentence for each person it was given,
    by the number they were given under."""

    reasons: list[_ReasonLine]


class RecommenderReason(BaseModel):
    user_id: uuid.UUID
    reason: str


class RecommenderReasons(BaseModel):
    """The AI's sentence for each of the best-fit connections (Module 10.8). A
    connection with no sentence here keeps the plain reasons."""

    items: list[RecommenderReason]


class RecommendationDraft(BaseModel):
    """An AI-drafted recommendation (#146) - the endorser edits before submitting."""

    recommendation: str


# --- what a company sees (Module 5C.1) ----------------------------------------


class CompanyRecommendation(BaseModel):
    """One submitted recommendation, as the job's company sees it.

    Never the candidate's note to the endorser, a decline reason, or anything
    from a recommendation that isn't submitted.
    """

    id: uuid.UUID
    recommender: PersonSummary
    candidate: PersonSummary
    # How the two know each other, from their verified emails (ADR 0023).
    relationship: ConnectionType
    recommendation: str
    submitted_at: datetime
    # A referral comes from someone with a verified work email at the company.
    type: Literal["recommendation", "employee_referral"]
    reference_code: str | None
    bonus_eligible: bool | None
    company_status: CompanyStatus | None


class ReceivedRecommendation(BaseModel):
    """A submitted recommendation about the candidate, as their CV shows it
    (#168): who wrote it, how they know each other, and what they wrote."""

    id: uuid.UUID
    recommender: PersonSummary
    relationship: ConnectionType
    recommendation: str
    submitted_at: datetime


class CompanyResponse(BaseModel):
    status: CompanyStatus


class CompanyRecommendationPage(BaseModel):
    items: list[CompanyRecommendation]
    total: int


class RequestNoteDraftRequest(BaseModel):
    """Who I am about to ask, and for which job."""

    model_config = ConfigDict(extra="forbid")

    job_id: uuid.UUID
    endorser_id: uuid.UUID


class RequestNoteDraft(BaseModel):
    """An AI-drafted note to send with a request. The candidate edits it."""

    note: str = Field(min_length=1, max_length=600)


class ProfileRecommendation(BaseModel):
    """A recommendation as a profile shows it (#261)."""

    id: uuid.UUID
    recommender: PersonSummary
    relationship: ConnectionType
    recommendation: str
    job_title: str
    company_name: str
    # Only meaningful to the person it is about, who can turn it on and off.
    shown: bool


class OpenTo(BaseModel):
    """What someone is looking for (#262). Never the salary they expect."""

    desired_roles: list[str]
    work_mode: str | None
    preferred_locations: list[str]
    available_from: date | None


class ProfileTrust(BaseModel):
    """GET /recommendations/about/{user_id}: why to trust the person on this
    profile (#260 to #263). Counts are public; a recommendation's words only when
    its subject turned it on."""

    recommendations: int
    referrals: int
    connections: int
    shown: list[ProfileRecommendation]
    open_to: OpenTo | None
    # What the viewer and this person have both verified: "university", "employer".
    in_common: list[str]


class ShowOnProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    show: bool
