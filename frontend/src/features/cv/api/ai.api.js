import { api } from '@/shared/api/client'

/**
 * POST /api/v1/cvs/{id}/ai/improve - a rewrite of the summary or one bullet.
 * Nothing is saved: the editor shows it and the user decides (#171).
 *
 * @param {string} cvId
 * @param {{ part: 'summary' | 'bullet', text: string }} passage - 10 to 1000
 *   characters (a bullet at most 300)
 * @returns {Promise<{ text: string }>}
 */
export async function improveText(cvId, { part, text }) {
  const response = await api.post(`/api/v1/cvs/${cvId}/ai/improve`, { part, text })
  return response.data
}

/**
 * The AI's part of a tailoring: a summary for the job, skills it lists that
 * the CV lacks, and short suggestions.
 *
 * @typedef {object} TailorAdvice
 * @property {string} summary
 * @property {string[]} skills_to_add - only skills the job lists
 * @property {string[]} suggestions
 */

/**
 * POST /api/v1/cvs/{id}/ai/tailor - how the *saved* CV fits a job. The score
 * works without the AI, so `advice` is null when the AI is unavailable and the
 * score still comes back (#171).
 *
 * @param {string} cvId
 * @param {string} jobId
 * @returns {Promise<{ match: number | null, matched_skills: string[], missing_skills: string[], advice: TailorAdvice | null }>}
 */
export async function tailorCv(cvId, jobId) {
  const response = await api.post(`/api/v1/cvs/${cvId}/ai/tailor`, { job_id: jobId })
  return response.data
}

/**
 * GET /api/v1/jobs?q= - open jobs to tailor for. Kept in this feature rather
 * than borrowed from the jobs feature, so the features don't import each other
 * in a ring (jobs -> recommendations -> cv).
 *
 * @param {string} q
 * @returns {Promise<{ id: string, title: string, company: { name: string } }[]>}
 */
export async function searchOpenJobs(q) {
  const response = await api.get('/api/v1/jobs', { params: { q: q || undefined, limit: 20 } })
  return response.data.items
}
