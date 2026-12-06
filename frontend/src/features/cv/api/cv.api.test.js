import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { downloadCvPdf } from './cv.api'

afterEach(() => restoreNetwork())

describe('downloadCvPdf', () => {
  it('returns the file and the name the server gave it', async () => {
    const pdf = new Blob(['%PDF-'], { type: 'application/pdf' })
    const requested = []
    fakeNetwork((config) => {
      requested.push({ url: config.url, responseType: config.responseType })
      return {
        ...ok(config, pdf),
        headers: { 'content-disposition': 'attachment; filename="Backend-CV.pdf"' },
      }
    })

    const result = await downloadCvPdf('cv-1')

    expect(result.blob).toBe(pdf)
    expect(result.filename).toBe('Backend-CV.pdf')
    expect(requested).toEqual([{ url: '/api/v1/cvs/cv-1/pdf', responseType: 'blob' }])
  })

  it('makes a refusal readable: its JSON arrives as a blob', async () => {
    fakeNetwork((config) => {
      const error = new Error('refused')
      error.response = {
        status: 422,
        config,
        data: new Blob([
          JSON.stringify({ detail: 'This CV runs past 3 pages.', code: 'unprocessable' }),
        ]),
      }
      throw error
    })

    const error = await downloadCvPdf('cv-1').catch((caught) => caught)

    expect(error.response.data.detail).toBe('This CV runs past 3 pages.')
  })

  it('leaves an error that is not JSON alone', async () => {
    fakeNetwork((config) => {
      const error = new Error('refused')
      error.response = { status: 502, config, data: new Blob(['Bad gateway']) }
      throw error
    })

    const error = await downloadCvPdf('cv-1').catch((caught) => caught)

    expect(error.response.status).toBe(502)
  })
})
