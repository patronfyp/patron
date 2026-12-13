import { api } from '@/shared/api/client'

/**
 * POST /api/v1/jobs/ai/salary - what a job pays, monthly PKR: the AI's estimate
 * of the market for that title and city, and the range of our own open jobs
 * like it. `market` is null when the AI is unavailable; `ours.low` is null below
 * three jobs.
 *
 * @param {{ title: string, location?: string, level?: string, job_type?: string,
 *   work_mode?: string, skills?: string[] }} job
 * @returns {Promise<{ market: { low: number, high: number, note: string } | null,
 *   ours: { count: number, low: number | null, high: number | null, same_level: boolean } }>}
 */
export async function estimateSalary(job) {
  const response = await api.post('/api/v1/jobs/ai/salary', job)
  return response.data
}
