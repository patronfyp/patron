import { api } from '@/shared/api/client'

/**
 * GET /api/v1/profile/{userId}/portfolio - the CV sections on a profile:
 * experience, education, projects, certifications, languages, achievements.
 * Empty for others unless the owner turned it on.
 */
export async function getProfilePortfolio(userId) {
  const response = await api.get(`/api/v1/profile/${userId}/portfolio`)
  return response.data
}
