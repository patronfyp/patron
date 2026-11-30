import { api } from '@/shared/api/client'

/** GET /api/v1/ai/status - whether AI features can be offered at all. */
export async function getAiStatus() {
  const response = await api.get('/api/v1/ai/status')
  return response.data
}
