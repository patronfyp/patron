"""The two endorsement mechanisms built on one flow (ADR 0019, 0028, 0032):
what differs between a recommendation and an employee referral in words, links
and notices. Who may give one is a rule, and lives in the service."""

from dataclasses import dataclass

from app.modules.notifications.models import NotificationType

from .models import EndorsementType


@dataclass(frozen=True)
class Kind:
    type: EndorsementType
    noun: str  # "recommendation"
    verb: str  # "recommend"
    past: str  # "recommended"
    path: str  # the app's and the API's path: "recommendations"
    requested: NotificationType
    submitted: NotificationType
    offered: NotificationType
    accepted: NotificationType
    declined: NotificationType
    withdrawn: NotificationType
    answered: NotificationType  # by the company

    @property
    def not_found(self) -> str:
        return f"{self.noun.capitalize()} not found"


RECOMMENDATION = Kind(
    type=EndorsementType.RECOMMENDATION,
    noun="recommendation",
    verb="recommend",
    past="recommended",
    path="recommendations",
    requested=NotificationType.RECOMMENDATION_REQUESTED,
    submitted=NotificationType.RECOMMENDATION_SUBMITTED,
    offered=NotificationType.RECOMMENDATION_OFFERED,
    accepted=NotificationType.RECOMMENDATION_ACCEPTED,
    declined=NotificationType.RECOMMENDATION_DECLINED,
    withdrawn=NotificationType.RECOMMENDATION_WITHDRAWN,
    answered=NotificationType.RECOMMENDATION_ANSWERED,
)

REFERRAL = Kind(
    type=EndorsementType.EMPLOYEE_REFERRAL,
    noun="referral",
    verb="refer",
    past="referred",
    path="referrals",
    requested=NotificationType.REFERRAL_REQUESTED,
    submitted=NotificationType.REFERRAL_SUBMITTED,
    offered=NotificationType.REFERRAL_OFFERED,
    accepted=NotificationType.REFERRAL_ACCEPTED,
    declined=NotificationType.REFERRAL_DECLINED,
    withdrawn=NotificationType.REFERRAL_WITHDRAWN,
    answered=NotificationType.REFERRAL_ANSWERED,
)
