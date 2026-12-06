import { api } from '@/shared/api/client'

/**
 * GET /api/v1/skills?q= - up to 10 skill names that start with what was
 * typed, most used first (#174, ADR 0031). Case and spaces don't matter.
 *
 * @param {string} q
 * @returns {Promise<string[]>}
 */
export async function suggestSkills(q) {
  const response = await api.get('/api/v1/skills', { params: { q } })
  return response.data.items
}
