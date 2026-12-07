// RecommendationStatus in backend/app/modules/endorsements/schemas.py (ADR 0028).
export const STATUS_META = {
  requested: { label: 'Waiting for a reply', tone: 'warning' },
  awaiting_consent: { label: 'Awaiting consent', tone: 'warning' },
  submitted: { label: 'Submitted', tone: 'accent' },
  declined: { label: 'Declined', tone: 'danger' },
  withdrawn: { label: 'Withdrawn', tone: 'neutral' },
  expired: { label: 'Expired', tone: 'neutral' },
}

// The company's answer (ADR 0032), after the company's name.
export const COMPANY_ANSWERS = {
  reviewed: 'has reviewed this.',
  shortlisted: 'shortlisted this.',
  rejected: 'didn’t take this forward.',
}

export const MIN_RECOMMENDATION = 50
export const MAX_RECOMMENDATION = 3000
export const MAX_NOTE = 1000
export const MAX_DECLINE_REASON = 500

/** "For Software Engineer III at Garner". */
export function forJob(job) {
  return `For ${job.title} at ${job.company.name}`
}
