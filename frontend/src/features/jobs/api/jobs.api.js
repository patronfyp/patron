import { api } from '@/shared/api/client'

/**
 * The backend's JobRead (#106/#109) - a draft job on the signed-in user's company.
 *
 * @typedef {object} Job
 * @property {string} id
 * @property {string} title
 * @property {string} location
 * @property {'on_site' | 'hybrid' | 'remote'} work_mode
 * @property {number | null} salary_min - monthly PKR
 * @property {number | null} salary_max - monthly PKR
 * @property {number} openings - 1-50
 * @property {string | null} description
 * @property {string | null} requirements
 * @property {'full_time' | 'part_time' | 'contract' | 'internship' | null} job_type
 * @property {'intern' | 'junior' | 'mid' | 'senior' | 'lead' | null} level
 * @property {string[]} skills
 * @property {'draft' | 'open' | 'closed' | 'expired'} status - ADR 0025
 * @property {string | null} published_at
 * @property {string | null} expires_at
 * @property {string | null} closed_at
 * @property {string} created_at
 * @property {number} recommendation_count - submitted recommendations only (#147)
 */

/**
 * One submitted recommendation or referral, as the job's company sees it
 * (#147, #205, ADR 0032).
 *
 * @typedef {object} CompanyRecommendation
 * @property {string} id
 * @property {import('@/features/connections/api/connections.api').PersonSummary} recommender
 * @property {import('@/features/connections/api/connections.api').PersonSummary} candidate
 * @property {'professional' | 'alumni' | 'both'} relationship
 * @property {string} recommendation
 * @property {string} submitted_at
 * @property {'recommendation' | 'employee_referral'} type
 * @property {string | null} reference_code - a referral's "REF-xxxxxx"
 * @property {boolean | null} bonus_eligible - a referral only
 * @property {'reviewed' | 'shortlisted' | 'rejected' | null} company_status
 */

/** GET /api/v1/companies/me/jobs - the first 100, for onboarding's Hiring step. */
export async function getJobs() {
  // The list is paged (`{ items, total }`, newest first); onboarding shows
  // the first page, which holds every draft a new company could have.
  const response = await api.get('/api/v1/companies/me/jobs', { params: { limit: 100 } })
  return response.data.items
}

/** POST /api/v1/companies/me/jobs - always created as a draft. */
export async function createJob(job) {
  const response = await api.post('/api/v1/companies/me/jobs', job)
  return response.data
}

/**
 * POST /api/v1/companies/me/jobs/ai/description - a draft from the role's
 * basic details (#141). Nothing is saved; the recruiter edits it first.
 *
 * @param {{ title: string, level?: string, job_type?: string, work_mode?: string, skills?: string[], notes?: string }} details
 * @returns {Promise<{ description: string, requirements: string }>}
 */
export async function draftJobDescription(details) {
  const response = await api.post('/api/v1/companies/me/jobs/ai/description', details)
  return response.data
}

/** PATCH /api/v1/companies/me/jobs/{id} - only the fields sent change. */
export async function updateJob({ id, ...changes }) {
  const response = await api.patch(`/api/v1/companies/me/jobs/${id}`, changes)
  return response.data
}

/** DELETE /api/v1/companies/me/jobs/{id}. */
export async function deleteJob(id) {
  await api.delete(`/api/v1/companies/me/jobs/${id}`)
}

/**
 * One page of the company's jobs, newest first (#129).
 *
 * @param {{ status?: string, limit: number, offset: number }} params
 * @returns {Promise<{ items: Job[], total: number }>}
 */
export async function listCompanyJobs({ status, limit, offset }) {
  const response = await api.get('/api/v1/companies/me/jobs', {
    params: { status, limit, offset },
  })
  return response.data
}

/** GET /api/v1/companies/me/jobs/{id}. */
export async function getCompanyJob(id) {
  const response = await api.get(`/api/v1/companies/me/jobs/${id}`)
  return response.data
}

/**
 * GET /api/v1/companies/me/jobs/{id}/recommendations - submitted only,
 * newest first (#147). Any member of the company can read them.
 *
 * @returns {Promise<{ items: CompanyRecommendation[], total: number }>}
 */
export async function listJobRecommendations(jobId, { limit, offset }) {
  const response = await api.get(`/api/v1/companies/me/jobs/${jobId}/recommendations`, {
    params: { limit, offset },
  })
  return response.data
}

/**
 * PUT .../{jobId}/recommendations/{id}/response - reviewed, shortlisted or
 * rejected; it can be moved between the three later, never back to empty
 * (ADR 0032 decision 8). Owners and recruiters only; interviewers get 403.
 */
export async function answerJobRecommendation({ jobId, id, status }) {
  const response = await api.put(
    `/api/v1/companies/me/jobs/${jobId}/recommendations/${id}/response`,
    { status },
  )
  return response.data
}

/** POST .../{id}/publish - a draft opens for `open_days` (7-90). */
export async function publishJob({ id, openDays }) {
  const response = await api.post(`/api/v1/companies/me/jobs/${id}/publish`, {
    open_days: openDays,
  })
  return response.data
}

/** POST .../{id}/close - an open or expired job stops taking candidates. */
export async function closeJob(id) {
  const response = await api.post(`/api/v1/companies/me/jobs/${id}/close`)
  return response.data
}

/** POST .../{id}/reopen - a closed or expired job opens again, with a fresh expiry. */
export async function reopenJob({ id, openDays }) {
  const response = await api.post(`/api/v1/companies/me/jobs/${id}/reopen`, {
    open_days: openDays,
  })
  return response.data
}
