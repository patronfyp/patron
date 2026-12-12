import { api } from '@/shared/api/client'

/**
 * @typedef {object} AtsReport
 * @property {number} score - 0 to 100
 * @property {{ label: string, points: number, max_points: number, tip: string | null }[]} checks
 * @property {number} pages
 * @property {number} words
 */

/**
 * GET /api/v1/cvs/{id}/ats - how a hiring system would read the saved CV.
 * The server makes the same PDF the download gives and scores its text.
 *
 * @returns {Promise<AtsReport>}
 */
export async function getCvAtsReport(id) {
  const response = await api.get(`/api/v1/cvs/${id}/ats`)
  return response.data
}
