import { api } from '@/shared/api/client'
import { filenameFrom } from '@/shared/lib/saveBlob'

/**
 * The backend's CvSummary (#166, ADR 0030): one row of "My CVs", no content.
 *
 * @typedef {object} CvSummary
 * @property {string} id
 * @property {string} name
 * @property {'classic' | 'modern' | 'compact'} template
 * @property {boolean} is_default
 * @property {number} version - goes up by one on every saved edit
 * @property {string} updated_at
 */

/**
 * One job, degree, project or certificate.
 *
 * @typedef {object} CvEntry
 * @property {string} title
 * @property {string} organisation
 * @property {string} location
 * @property {string | null} start - "2024" or "2024-03"
 * @property {string | null} end
 * @property {boolean} current
 * @property {string[]} bullets
 */

/**
 * The CV's content (`CvData`): sent back whole on every save. Unknown fields
 * are refused by the server.
 *
 * @typedef {object} CvData
 * @property {{ full_name: string, headline: string, city: string, email: string, phone: string, links: string[] }} basics
 * @property {string} summary
 * @property {CvEntry[]} experience
 * @property {CvEntry[]} education
 * @property {string[]} skills
 * @property {CvEntry[]} projects
 * @property {CvEntry[]} certifications
 * @property {{ name: string, level: string }[]} languages
 * @property {{ heading: string, bullets: string[] }[]} custom
 * @property {string[]} recommendations - ids only (#168)
 * @property {{ order: string[], hidden: string[] }} layout
 */

/**
 * CvSummary with its content, its verified marks (worked out by the server,
 * one per entry, #167) and the chosen recommendations still submitted (#168).
 *
 * @typedef {CvSummary & {
 *   data: CvData,
 *   marks: { education: ({ domain: string } | null)[], experience: ({ domain: string } | null)[] },
 *   recommendations: object[],
 *   created_at: string,
 * }} Cv
 */

const URL = '/api/v1/cvs'

/** GET /api/v1/cvs - most recently edited first. */
export async function listCvs() {
  const response = await api.get(URL)
  return response.data.items
}

/** GET /api/v1/cvs/{id} */
export async function getCv(id) {
  const response = await api.get(`${URL}/${id}`)
  return response.data
}

/**
 * POST /api/v1/cvs - started from the profile unless `prefill` is false.
 *
 * @param {{ name: string, template: string, prefill: boolean }} cv
 */
export async function createCv(cv) {
  const response = await api.post(URL, cv)
  return response.data
}

/**
 * PUT /api/v1/cvs/{id} - the whole content and the version it started from.
 * A stale version is a 409 `cv_version_conflict` holding the saved copy in
 * `current`.
 */
export async function saveCv({ id, version, data }) {
  const response = await api.put(`${URL}/${id}`, { version, data })
  return response.data
}

/** PATCH /api/v1/cvs/{id} - name, template or default; the version stays. */
export async function updateCv({ id, ...changes }) {
  const response = await api.patch(`${URL}/${id}`, changes)
  return response.data
}

/** POST /api/v1/cvs/{id}/duplicate */
export async function duplicateCv(id) {
  const response = await api.post(`${URL}/${id}/duplicate`)
  return response.data
}

/**
 * GET /api/v1/cvs/{id}/pdf - the saved CV as a PDF, as a file the browser can
 * save. It is made from what is saved, not from what is on screen. A refusal
 * (more than 3 pages, too many PDFs this hour) comes back as a normal error
 * with its `detail`.
 *
 * @returns {Promise<{ blob: Blob, filename: string }>}
 */
export async function downloadCvPdf(id) {
  try {
    const response = await api.get(`${URL}/${id}/pdf`, { responseType: 'blob' })
    return {
      blob: response.data,
      filename: filenameFrom(response.headers['content-disposition'], 'cv.pdf'),
    }
  } catch (error) {
    // The error's JSON body arrives as a Blob when a blob was asked for.
    const body = error?.response?.data
    if (body instanceof Blob) {
      try {
        error.response.data = JSON.parse(await body.text())
      } catch {
        // Not JSON: leave it, the caller's fallback message is used.
      }
    }
    throw error
  }
}

/** DELETE /api/v1/cvs/{id} */
export async function deleteCv(id) {
  await api.delete(`${URL}/${id}`)
}
