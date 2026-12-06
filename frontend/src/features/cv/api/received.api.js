import { api } from '@/shared/api/client'

/**
 * A recommendation I received that is submitted, as the picker needs it: the
 * backend's RecommendationRead (the recommendations feature has the full shape).
 *
 * @typedef {object} ReceivedRecommendation
 * @property {string} id
 * @property {import('@/features/connections/api/connections.api').PersonSummary} endorser
 * @property {string | null} recommendation
 * @property {{ title: string, company: { name: string } }} job
 * @property {string | null} responded_at
 */

/** The most the picker lists. A candidate with more sees the newest. */
const PAGE = 50

/**
 * GET /api/v1/recommendations?as=candidate&status=submitted - the ones that
 * can go on a CV (#168). Kept here, not borrowed from the recommendations
 * feature, so the two features don't import each other.
 *
 * @returns {Promise<ReceivedRecommendation[]>}
 */
export async function listReceivedRecommendations() {
  const response = await api.get('/api/v1/recommendations', {
    params: { as: 'candidate', status: 'submitted', limit: PAGE },
  })
  return response.data.items
}
