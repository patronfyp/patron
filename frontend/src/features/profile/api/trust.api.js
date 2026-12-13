import { api } from '@/shared/api/client'

/**
 * GET /api/v1/recommendations/about/{userId} - counts, the recommendations they
 * chose to show (all of them, on your own), what they are open to and what you
 * have in common.
 */
export async function getProfileTrust(userId) {
  const response = await api.get(`/api/v1/recommendations/about/${userId}`)
  return response.data
}

/** PUT /api/v1/recommendations/{id}/profile - show one on my profile, or hide it. */
export async function setShownOnProfile({ id, show }) {
  await api.put(`/api/v1/recommendations/${id}/profile`, { show })
}
