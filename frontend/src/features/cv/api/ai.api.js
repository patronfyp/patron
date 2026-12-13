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

/**
 * POST /api/v1/cvs/{id}/ai/write - a summary and better bullets for the whole
 * *saved* CV, with questions for what only the person knows. Send the answers
 * back to write again. Nothing is saved.
 *
 * @param {string} cvId
 * @param {{ question: string, answer: string }[]} answers - at most 5
 * @returns {Promise<{ summary: string | null, entries: { section: 'experience' | 'projects', index: number, title: string, before: string[], after: string[] }[], questions: string[] }>}
 */
export async function writeCv(cvId, answers) {
  const response = await api.post(`/api/v1/cvs/${cvId}/ai/write`, { answers })
  return response.data
}

/**
 * POST /api/v1/cvs/{id}/ai/build - CV content from a few lines the person wrote
 * about themselves. Nothing is saved.
 *
 * @param {string} cvId
 * @param {string} notes - 30 to 2000 characters
 * @returns {Promise<{ summary: string | null, experience: object[], projects: object[], skills: string[] }>}
 */
export async function buildCv(cvId, notes) {
  const response = await api.post(`/api/v1/cvs/${cvId}/ai/build`, { notes })
  return response.data
}
