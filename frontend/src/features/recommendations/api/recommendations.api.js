import { api } from '@/shared/api/client'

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
 */

/** POST /api/v1/recommendations/requests - ask a connection to recommend me for an open job. */
export async function requestRecommendation({ jobId, endorserId, note }) {
  const response = await api.post('/api/v1/recommendations/requests', {
    job_id: jobId,
    endorser_id: endorserId,
    note: note || null,
  })
  return response.data
}

/**
 * POST /api/v1/recommendations - recommend a connection for an open job,
 * unasked. Waits for their consent before it reaches the company (5B).
 */
export async function recommendSomeone({ jobId, candidateId, recommendation }) {
  const response = await api.post('/api/v1/recommendations', {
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
export async function listRecommendations({ side, ...rest }) {
  const response = await api.get('/api/v1/recommendations', { params: { as: side, ...rest } })
  return response.data
}

/** GET /api/v1/recommendations/{id} */
export async function getRecommendation(id) {
  const response = await api.get(`/api/v1/recommendations/${id}`)
  return response.data
}

/**
 * POST /api/v1/recommendations/{id}/ai/draft - a draft from the candidate's
 * profile and the job's requirements (#146). Nothing is submitted.
 *
 * @returns {Promise<{ recommendation: string }>}
 */
export async function draftRecommendation(id) {
  const response = await api.post(`/api/v1/recommendations/${id}/ai/draft`)
  return response.data
}

/** POST /api/v1/recommendations/{id}/submit - the endorser writes and submits it. */
export async function submitRecommendation(id, recommendation) {
  const response = await api.post(`/api/v1/recommendations/${id}/submit`, { recommendation })
  return response.data
}

/** POST /api/v1/recommendations/{id}/accept - the candidate agrees to be put forward (5B.4). */
export async function acceptRecommendation(id) {
  const response = await api.post(`/api/v1/recommendations/${id}/accept`)
  return response.data
}

/** POST /api/v1/recommendations/{id}/decline - whoever it waits on. */
export async function declineRecommendation(id, reason) {
  const response = await api.post(`/api/v1/recommendations/${id}/decline`, {
    reason: reason || null,
  })
  return response.data
}

/** POST /api/v1/recommendations/{id}/withdraw - either side, while it's still live. */
export async function withdrawRecommendation(id) {
  const response = await api.post(`/api/v1/recommendations/${id}/withdraw`)
  return response.data
}

/**
 * GET /api/v1/recommendations/{id}/cv - the candidate's CV, as a file the
 * browser can save. Only while the request is still waiting for an answer.
 *
 * @returns {Promise<{ blob: Blob, filename: string }>}
 */
export async function downloadCandidateCv(id) {
  const response = await api.get(`/api/v1/recommendations/${id}/cv`, { responseType: 'blob' })
  const disposition = response.headers['content-disposition'] ?? ''
  const filename = decodeURIComponent(disposition.match(/filename\*=UTF-8''([^;]+)/)?.[1] ?? 'cv')
  return { blob: response.data, filename }
}
