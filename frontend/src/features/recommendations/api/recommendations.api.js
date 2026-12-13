import { api } from '@/shared/api/client'
import { filenameFrom } from '@/shared/lib/saveBlob'

import { RECOMMENDATION } from '../lib/kinds'

// Every call takes a `kind` last: recommendations (the default) or referrals,
// which the backend serves at the same shapes (ADR 0032).
const base = (kind) => `/api/v1/${kind.path}`

/**
 * @typedef {object} JobBrief
 * @property {string} id
 * @property {string} title
 * @property {'draft' | 'open' | 'closed' | 'expired'} status
 * @property {{ id: string, name: string, domain: string, logo_url: string | null }} company
 */

/**
 * @typedef {'requested' | 'awaiting_consent' | 'submitted' | 'declined' | 'withdrawn' | 'expired'} RecommendationStatus
 * @typedef {'candidate' | 'endorser'} RecommendationSide
 */

/**
 * One recommendation, as one of its two people sees it - the backend's
 * RecommendationRead (backend/app/modules/endorsements/schemas.py).
 *
 * @typedef {object} Recommendation
 * @property {string} id
 * @property {RecommendationSide} initiated_by
 * @property {RecommendationStatus} status
 * @property {RecommendationSide} my_side - which side the signed-in user is on
 * @property {JobBrief} job
 * @property {import('@/features/connections/api/connections.api').PersonSummary} candidate
 * @property {import('@/features/connections/api/connections.api').PersonSummary} endorser
 * @property {string | null} request_note
 * @property {string | null} recommendation
 * @property {string | null} decline_reason - only ever filled for whoever declined
 * @property {boolean} withdrawn_by_me
 * @property {string | null} expires_at
 * @property {string | null} responded_at
 * @property {string} created_at
 * @property {string | null} [reference_code] - referrals only
 * @property {boolean | null} [bonus_eligible] - referrals only
 */

/**
 * POST /api/v1/recommendations/requests - ask a connection to recommend me for
 * an open job. `cvId`, if given, is one of my CV Builder CVs for them to read
 * while they decide (#170); without it they read my uploaded CV.
 */
export async function requestRecommendation(
  { jobId, endorserId, note, cvId },
  kind = RECOMMENDATION,
) {
  const response = await api.post(`${base(kind)}/requests`, {
    job_id: jobId,
    endorser_id: endorserId,
    note: note || null,
    ...(cvId ? { cv_id: cvId } : {}),
  })
  return response.data
}

/**
 * POST /api/v1/recommendations - recommend a connection for an open job,
 * unasked. Waits for their consent before it reaches the company (5B).
 */
export async function recommendSomeone(
  { jobId, candidateId, recommendation },
  kind = RECOMMENDATION,
) {
  const response = await api.post(base(kind), {
    job_id: jobId,
    candidate_id: candidateId,
    recommendation,
  })
  return response.data
}

/**
 * GET /api/v1/recommendations - my recommendations, newest first, 20 at a time.
 *
 * @param {{ side: RecommendationSide, status?: RecommendationStatus, limit?: number, offset?: number }} params
 * @returns {Promise<{ items: Recommendation[], total: number }>}
 */
export async function listRecommendations({ side, ...rest }, kind = RECOMMENDATION) {
  const response = await api.get(base(kind), { params: { as: side, ...rest } })
  return response.data
}

/** GET /api/v1/recommendations/{id} */
export async function getRecommendation(id, kind = RECOMMENDATION) {
  const response = await api.get(`${base(kind)}/${id}`)
  return response.data
}

/**
 * POST /api/v1/recommendations/{id}/ai/draft - a draft from the candidate's
 * profile and the job's requirements (#146). Nothing is submitted.
 *
 * @returns {Promise<{ recommendation: string }>}
 */
export async function draftRecommendation(id, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/${id}/ai/draft`)
  return response.data
}

/** POST /api/v1/recommendations/{id}/submit - the endorser writes and submits it. */
export async function submitRecommendation(id, recommendation, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/${id}/submit`, { recommendation })
  return response.data
}

/** POST /api/v1/recommendations/{id}/accept - the candidate agrees to be put forward (5B.4). */
export async function acceptRecommendation(id, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/${id}/accept`)
  return response.data
}

/** POST /api/v1/recommendations/{id}/decline - whoever it waits on. */
export async function declineRecommendation(id, reason, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/${id}/decline`, {
    reason: reason || null,
  })
  return response.data
}

/** POST /api/v1/recommendations/{id}/withdraw - either side, while it's still live. */
export async function withdrawRecommendation(id, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/${id}/withdraw`)
  return response.data
}

/**
 * GET /api/v1/recommendations/{id}/cv - the candidate's CV, as a file the
 * browser can save. Only while the request is still waiting for an answer.
 *
 * @returns {Promise<{ blob: Blob, filename: string }>}
 */
export async function downloadCandidateCv(id, kind = RECOMMENDATION) {
  const response = await api.get(`${base(kind)}/${id}/cv`, { responseType: 'blob' })
  const filename = filenameFrom(response.headers['content-disposition'], 'cv')
  return { blob: response.data, filename }
}

/**
 * GET /api/v1/recommendations/suggestions (Module 10.8) - my connections for one
 * open job, the likeliest recommenders first. Worked out by fixed rules, not AI.
 *
 * @param {{ jobId: string, q?: string, limit?: number }} params
 * @returns {Promise<{ items: { person: import('@/features/connections/api/connections.api').PersonSummary,
 *   score: number, best_fit: boolean, reasons: string[] }[], total: number }>}
 */
export async function getRecommenderSuggestions({ jobId, q, limit }) {
  const response = await api.get('/api/v1/recommendations/suggestions', {
    params: { job_id: jobId, q, limit },
  })
  return response.data
}

/**
 * POST /api/v1/referrals/options/explain (Module 10.9) - the AI's sentence for
 * each of the best-fit referrers of one job. Cached on the server; fails with
 * 503 when AI is down.
 *
 * @param {string} jobId
 * @returns {Promise<{ items: { user_id: string, reason: string }[] }>}
 */
export async function explainReferrers(jobId) {
  const response = await api.post('/api/v1/referrals/options/explain', null, {
    params: { job_id: jobId },
  })
  return response.data
}

/**
 * POST /api/v1/recommendations/suggestions/explain (Module 10.8) - the AI's
 * sentence for each of the best-fit connections of one job. Cached on the
 * server; it may be missing for some, and fails with 503 when AI is down.
 *
 * @param {string} jobId
 * @returns {Promise<{ items: { user_id: string, reason: string }[] }>}
 */
export async function explainRecommenders(jobId) {
  const response = await api.post('/api/v1/recommendations/suggestions/explain', null, {
    params: { job_id: jobId },
  })
  return response.data
}

/**
 * GET /api/v1/referrals/options - for one open job: which of my connections
 * can refer me, and whether I can refer others.
 *
 * @returns {Promise<{ accepts_referrals: boolean, can_refer: boolean,
 *   referrers: import('@/features/connections/api/connections.api').PersonSummary[] }>}
 */
export async function getReferralOptions(jobId) {
  const response = await api.get('/api/v1/referrals/options', { params: { job_id: jobId } })
  return response.data
}

/**
 * POST /api/v1/{kind}/requests/ai/note - a short note for a request, written by
 * the AI from my profile and the job. Nothing is sent.
 *
 * @returns {Promise<{ note: string }>}
 */
export async function draftRequestNote({ jobId, endorserId }, kind = RECOMMENDATION) {
  const response = await api.post(`${base(kind)}/requests/ai/note`, {
    job_id: jobId,
    endorser_id: endorserId,
  })
  return response.data
}
