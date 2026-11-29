import { api } from '@/shared/api/client'

/**
 * The backend's JobCard (#130, ADR 0026): an open job on the board, without
 * the long text.
 *
 * @typedef {object} BoardJob
 * @property {string} id
 * @property {string} title
 * @property {string} location
 * @property {'on_site' | 'hybrid' | 'remote'} work_mode
 * @property {string | null} job_type
 * @property {string | null} level
 * @property {number | null} salary_min - monthly PKR
 * @property {number | null} salary_max - monthly PKR
 * @property {number} openings
 * @property {string[]} skills
 * @property {string | null} published_at
 * @property {string | null} expires_at
 * @property {{ id: string, name: string, domain: string, logo_url: string | null }} company
 * @property {boolean} saved - by the signed-in user
 * @property {'open' | 'closed' | 'expired' | 'draft'} status
 */

/**
 * GET /api/v1/jobs - open jobs, newest first. Lists repeat the key
 * (`level=mid&level=senior`), which is what FastAPI reads.
 *
 * @param {object} params - q, location, work_mode[], job_type[], level[], salary_min, skills[], limit, offset
 * @returns {Promise<{ items: BoardJob[], total: number }>}
 */
export async function searchJobs(params) {
  const response = await api.get('/api/v1/jobs', {
    params,
    paramsSerializer: { indexes: null },
  })
  return response.data
}

/** GET /api/v1/jobs/{id} - the card plus `description` and `requirements`. */
export async function getBoardJob(id) {
  const response = await api.get(`/api/v1/jobs/${id}`)
  return response.data
}

/** GET /api/v1/jobs/saved - last saved first, closed ones included. */
export async function listSavedJobs({ limit, offset }) {
  const response = await api.get('/api/v1/jobs/saved', { params: { limit, offset } })
  return response.data
}

/** PUT /api/v1/jobs/{id}/save - saving twice is fine. */
export async function saveJob(id) {
  await api.put(`/api/v1/jobs/${id}/save`)
}

/** DELETE /api/v1/jobs/{id}/save - unsaving twice is fine. */
export async function unsaveJob(id) {
  await api.delete(`/api/v1/jobs/${id}/save`)
}
