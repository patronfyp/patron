import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { saveBlob } from '@/shared/lib/saveBlob'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { savedCv } from '../test/cvData'

import CvEditorPage from './CvEditorPage'

// The PDF's download itself is the browser's: only what is handed over is checked.
vi.mock('@/shared/lib/saveBlob', async (original) => ({
  ...(await original()),
  saveBlob: vi.fn(),
}))

const URL = '/api/v1/cvs/cv-1'

function httpError(config, status, data) {
  const error = new Error(`status ${status}`)
  error.response = { status, data, config }
  return error
}

/**
 * A fake API holding one CV; `onPut` decides each save's answer. `received` is
 * the recommendations I can choose from, `skills` what the autocomplete offers.
 */
function setup({ cv = savedCv(), onPut, received = [], skills = [], pdf } = {}) {
  const writes = []
  fakeNetwork((config) => {
    if (config.method === 'get' && config.url === URL) {
      if (!cv) throw httpError(config, 404, { detail: 'CV not found', code: 'not_found' })
      return ok(config, cv)
    }
    // Reads for the pickers: never counted as writes.
    if (config.method === 'get' && config.url === '/api/v1/recommendations') {
      return ok(config, { items: received, total: received.length })
    }
    if (config.method === 'get' && config.url === '/api/v1/skills') {
      return ok(config, { items: skills })
    }
    if (config.method === 'get' && config.url === `${URL}/pdf`) {
      // Recorded with the writes: whether it came before or after a save matters.
      writes.push({ method: 'get', url: config.url })
      if (pdf) return pdf(config)
      return {
        ...ok(config, new Blob(['%PDF-'])),
        headers: { 'content-disposition': 'attachment; filename="Backend-CV.pdf"' },
      }
    }
    const body = config.data ? JSON.parse(config.data) : {}
    writes.push({ method: config.method, url: config.url, body })
    if (config.method === 'put') {
      if (onPut) return onPut(config, body, writes.length)
      return ok(config, { ...cv, version: body.version + 1, data: body.data })
    }
    if (config.method === 'patch') return ok(config, { ...cv, ...body })
    return ok(config, {})
  })
  return writes
}

function renderEditor() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/cvs/cv-1']}>
          <Routes>
            <Route path="/cvs" element={<p>My CVs list</p>} />
            <Route path="/cvs/:cvId" element={<CvEditorPage />} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  restoreNetwork()
  vi.mocked(saveBlob).mockClear()
})

describe('CvEditorPage', () => {
  it('shows the saved CV in the form, with its verified mark', async () => {
    setup()
    renderEditor()

    expect(await screen.findByRole('heading', { name: 'Backend CV' })).toBeInTheDocument()
    expect(screen.getByLabelText('Full name')).toHaveValue('Ali Khan')
    expect(screen.getByLabelText('A few lines about you')).toHaveValue('I build APIs.')
    expect(screen.getByLabelText('Degree')).toHaveValue('BSc Computer Science')
    expect(screen.getByText('Verified · lums.edu.pk')).toBeInTheDocument()
    expect(
      within(screen.getByRole('region', { name: 'Skills' })).getByText('Python'),
    ).toBeInTheDocument()
  })

  it('saves the whole content with the version it started from', async () => {
    const writes = setup()
    renderEditor()

    const summary = await screen.findByLabelText('A few lines about you')
    await userEvent.clear(summary)
    await userEvent.type(summary, '  Builds payment APIs.  ')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes).toHaveLength(1))
    const { method, url, body } = writes[0]
    expect(method).toBe('put')
    expect(url).toBe(URL)
    expect(body.version).toBe(1)
    expect(body.data.summary).toBe('Builds payment APIs.')
    expect(body.data.basics.full_name).toBe('Ali Khan')
    // What the form doesn't edit goes back as it was.
    expect(body.data.layout.order[0]).toBe('summary')
    expect(body.data.recommendations).toEqual([])
    expect(await screen.findByText('CV saved.')).toBeInTheDocument()
  })

  it('uses the returned version for the next save', async () => {
    const writes = setup()
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    await waitFor(() => expect(writes).toHaveLength(1))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes).toHaveLength(2))
    expect(writes.map((write) => write.body.version)).toEqual([1, 2])
  })

  it('adds an experience entry with dates and points, and drops blank points', async () => {
    const writes = setup()
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Add a role' }))
    const role = screen.getByRole('group', { name: 'Role 1' })
    await userEvent.type(within(role).getByLabelText('Job title'), 'Software Engineer')
    await userEvent.type(within(role).getByLabelText('Company'), 'Garner')
    await userEvent.click(within(role).getByRole('checkbox', { name: 'I’m still here' }))
    await userEvent.click(within(role).getByRole('button', { name: 'Add a point' }))
    await userEvent.type(within(role).getByLabelText('Points 1'), 'Built the payments API')
    await userEvent.click(within(role).getByRole('button', { name: 'Add a point' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0].body.data.experience).toEqual([
      {
        title: 'Software Engineer',
        organisation: 'Garner',
        location: '',
        start: null,
        end: null,
        current: true,
        bullets: ['Built the payments API'],
      },
    ])
  })

  it('offers both copies on a conflict, and keeps mine on the saved version', async () => {
    const theirs = savedCv({
      version: 3,
      data: { ...savedCv().data, summary: 'From the other tab' },
    })
    const writes = setup({
      onPut: (config, body, call) =>
        call === 1
          ? Promise.reject(
              httpError(config, 409, {
                detail: 'This CV was changed somewhere else.',
                code: 'cv_version_conflict',
                current: theirs,
              }),
            )
          : ok(config, { ...theirs, version: body.version + 1, data: body.data }),
    })
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    expect(await screen.findByText('This CV was changed somewhere else')).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: 'Keep mine' }))

    await waitFor(() => expect(writes).toHaveLength(2))
    expect(writes[1].body.version).toBe(3)
    expect(writes[1].body.data.summary).toBe('I build APIs.')
  })

  it('loads the saved copy when asked', async () => {
    const theirs = savedCv({
      version: 3,
      data: { ...savedCv().data, summary: 'From the other tab' },
    })
    setup({
      onPut: (config) =>
        Promise.reject(
          httpError(config, 409, { code: 'cv_version_conflict', detail: 'x', current: theirs }),
        ),
    })
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Use the saved copy' }))

    await waitFor(() =>
      expect(screen.getByLabelText('A few lines about you')).toHaveValue('From the other tab'),
    )
  })

  it('shows a field error the server returns', async () => {
    setup({
      onPut: (config) =>
        Promise.reject(
          httpError(config, 422, {
            detail: [{ loc: ['body', 'data', 'summary'], msg: 'Too long for a summary' }],
          }),
        ),
    })
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))

    expect(await screen.findAllByText('Too long for a summary')).not.toHaveLength(0)
  })

  it('changes the template without touching the content', async () => {
    const writes = setup()
    renderEditor()

    await userEvent.click(await screen.findByRole('combobox', { name: 'Template' }))
    await userEvent.click(await screen.findByTitle('Modern'))

    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0]).toEqual({ method: 'patch', url: URL, body: { template: 'modern' } })
  })

  it('says so when the CV is not there', async () => {
    setup({ cv: null })
    renderEditor()

    expect(await screen.findByText('Couldn’t find that CV.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to my CVs' })).toHaveAttribute('href', '/cvs')
  })

  it('auto-saves after a pause in typing, with no toast', async () => {
    const writes = setup()
    renderEditor()

    const summary = await screen.findByLabelText('A few lines about you')
    await userEvent.type(summary, 'x')
    expect(screen.getByRole('status')).toHaveTextContent('Unsaved changes')

    await waitFor(() => expect(writes).toHaveLength(1), { timeout: 3000 })
    expect(writes[0].body.data.summary).toBe('I build APIs.x')
    expect(screen.queryByText('CV saved.')).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Saved'))
  }, 10000)

  it('flushes a pending edit when the page is left before the pause', async () => {
    const writes = setup()
    renderEditor()

    const summary = await screen.findByLabelText('A few lines about you')
    await userEvent.type(summary, 'x')
    await userEvent.click(screen.getByRole('link', { name: 'My CVs' }))

    expect(await screen.findByText('My CVs list')).toBeInTheDocument()
    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0].body.data.summary).toBe('I build APIs.x')
  })

  it('undoes the last change', async () => {
    const writes = setup()
    renderEditor()

    const summary = await screen.findByLabelText('A few lines about you')
    await userEvent.type(summary, 'x')
    expect(summary).toHaveValue('I build APIs.x')

    await userEvent.click(screen.getByRole('button', { name: 'Undo' }))

    expect(summary).toHaveValue('I build APIs.')
    expect(screen.getByRole('button', { name: 'Undo' })).toBeDisabled()

    // Settle the pending save so this test doesn't leave a dirty editor
    // behind for the auto-save effect to flush during teardown.
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    // Under load the 1.5 s auto-save can fire first: either way, what reaches
    // the server is the undone text.
    await waitFor(() => expect(writes.length).toBeGreaterThan(0))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Saved'))
    expect(writes.at(-1).body.data.summary).toBe('I build APIs.')
  })

  it('still saves an edit made after Undo, once the undo’s own save is done', async () => {
    const writes = setup()
    renderEditor()

    const summary = await screen.findByLabelText('A few lines about you')
    await userEvent.type(summary, 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Undo' }))
    await waitFor(() => expect(writes).toHaveLength(1), { timeout: 4000 })
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Saved'))

    await userEvent.type(summary, 'y')

    expect(screen.getByRole('status')).toHaveTextContent('Unsaved changes')
    await waitFor(() => expect(writes).toHaveLength(2), { timeout: 4000 })
    expect(writes[1].body.data.summary).toBe('I build APIs.y')
  }, 15000)

  it('saves an edit made after loading the saved copy', async () => {
    const theirs = savedCv({
      version: 3,
      data: { ...savedCv().data, summary: 'From the other tab' },
    })
    const writes = setup({
      onPut: (config, body, call) =>
        call === 1
          ? Promise.reject(
              httpError(config, 409, {
                detail: 'This CV was changed somewhere else.',
                code: 'cv_version_conflict',
                current: theirs,
              }),
            )
          : ok(config, { ...theirs, version: body.version + 1, data: body.data }),
    })
    renderEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Use the saved copy' }))
    const summary = screen.getByLabelText('A few lines about you')
    await waitFor(() => expect(summary).toHaveValue('From the other tab'))

    await userEvent.type(summary, '!')

    expect(screen.getByRole('status')).toHaveTextContent('Unsaved changes')
    await waitFor(() => expect(writes).toHaveLength(2), { timeout: 4000 })
    expect(writes[1].body.version).toBe(3)
    expect(writes[1].body.data.summary).toBe('From the other tab!')
  }, 15000)

  describe('the live preview and the sections', () => {
    const paper = () => within(screen.getByRole('document', { name: 'CV preview' }))
    const headings = () =>
      paper()
        .getAllByRole('heading', { level: 2 })
        .map((h) => h.textContent)

    it('shows the CV on paper and follows what is typed', async () => {
      setup()
      renderEditor()

      expect(await screen.findByRole('document', { name: 'CV preview' })).toBeInTheDocument()
      expect(paper().getByText('I build APIs.')).toBeInTheDocument()

      const summary = screen.getByLabelText('A few lines about you')
      await userEvent.clear(summary)
      await userEvent.type(summary, 'Builds payment APIs.')

      expect(await paper().findByText('Builds payment APIs.')).toBeInTheDocument()
      expect(paper().queryByText('I build APIs.')).not.toBeInTheDocument()
    })

    it('shows the verified mark the server worked out', async () => {
      setup()
      renderEditor()
      await screen.findByRole('document', { name: 'CV preview' })

      expect(await paper().findByText(/Verified · lums\.edu\.pk/)).toBeInTheDocument()
    })

    it('moves a section and saves the new order', async () => {
      const writes = setup()
      renderEditor()

      await userEvent.click(await screen.findByRole('button', { name: 'Move Skills up' }))
      await userEvent.click(screen.getByRole('button', { name: 'Move Skills up' }))

      await waitFor(() =>
        expect(headings().indexOf('Skills')).toBeLessThan(headings().indexOf('Education')),
      )
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(writes).toHaveLength(1))
      expect(writes[0].body.data.layout.order.slice(0, 3)).toEqual([
        'summary',
        'skills',
        'experience',
      ])
    })

    it('hides a section from the preview and saves that it is hidden', async () => {
      const writes = setup()
      renderEditor()
      await screen.findByRole('document', { name: 'CV preview' })

      expect(await paper().findByText('Python')).toBeInTheDocument()
      await userEvent.click(screen.getByRole('switch', { name: 'Show Skills' }))

      await waitFor(() => expect(paper().queryByText('Python')).not.toBeInTheDocument())
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(writes).toHaveLength(1))
      expect(writes[0].body.data.layout.hidden).toEqual(['skills'])
    })

    it('can move the first and last sections only one way', async () => {
      setup()
      renderEditor()

      expect(await screen.findByRole('button', { name: 'Move Summary up' })).toBeDisabled()
      expect(screen.getByRole('button', { name: 'Move Recommendations down' })).toBeDisabled()
    })

    it('takes turns with the form on a narrow screen', async () => {
      setup()
      renderEditor()
      const previewPane = (await screen.findByRole('document')).closest('[data-active]')
      expect(previewPane).toHaveAttribute('data-active', 'false')

      await userEvent.click(screen.getByText('Preview'))

      expect(previewPane).toHaveAttribute('data-active', 'true')
    })
  })

  describe('recommendations and skills', () => {
    const sara = {
      id: 'r-1',
      endorser: {
        user_id: 'u-sara',
        full_name: 'Sara',
        photo_url: null,
        avatar_url: null,
        headline: null,
        job_title: null,
        employer_name: null,
        university: null,
      },
      recommendation: 'Ali shipped our payments API on time.',
      job: { title: 'Backend Engineer', company: { name: 'Garner' } },
      responded_at: '2026-12-01T10:00:00Z',
    }
    const paper = () => within(screen.getByRole('document', { name: 'CV preview' }))

    it('shows a recommendation in the preview as soon as it is chosen, and saves its id', async () => {
      const writes = setup({ received: [sara] })
      renderEditor()

      await userEvent.click(
        await screen.findByRole('button', { name: 'Add the recommendation from Sara' }),
      )

      expect(
        await paper().findByText('“Ali shipped our payments API on time.”'),
      ).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(writes.length).toBeGreaterThan(0))
      expect(writes.at(-1).body.data.recommendations).toEqual(['r-1'])
    })

    it('shows a saved one with how the two know each other, and removing it takes it off', async () => {
      const cv = savedCv()
      cv.data = { ...cv.data, recommendations: ['r-1'] }
      cv.recommendations = [
        {
          id: 'r-1',
          recommender: sara.endorser,
          relationship: 'alumni',
          recommendation: sara.recommendation,
          submitted_at: '2026-12-01T10:00:00Z',
        },
      ]
      const writes = setup({ cv, received: [sara] })
      renderEditor()
      await screen.findByRole('document', { name: 'CV preview' })

      expect(await paper().findByText('— Sara, Fellow alumni, on Patron')).toBeInTheDocument()
      await userEvent.click(
        screen.getByRole('button', { name: 'Remove the recommendation from Sara' }),
      )

      await waitFor(() =>
        expect(paper().queryByText('— Sara, Fellow alumni, on Patron')).not.toBeInTheDocument(),
      )
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(writes.length).toBeGreaterThan(0))
      expect(writes.at(-1).body.data.recommendations).toEqual([])
    })

    it('suggests skills in the Skills box and saves the one picked', async () => {
      const writes = setup({ skills: ['PostgreSQL'] })
      renderEditor()

      await userEvent.type(await screen.findByRole('combobox', { name: 'Skills' }), 'pos')
      await userEvent.click(await screen.findByTitle('PostgreSQL'))
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))

      await waitFor(() => expect(writes.length).toBeGreaterThan(0))
      expect(writes.at(-1).body.data.skills).toEqual(['Python', 'PostgreSQL'])
    })
  })

  describe('the PDF', () => {
    it('downloads the saved CV under the name the server gave it', async () => {
      const writes = setup()
      renderEditor()

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      await waitFor(() => expect(saveBlob).toHaveBeenCalledOnce())
      expect(saveBlob.mock.calls[0][1]).toBe('Backend-CV.pdf')
      // Nothing was unsaved, so nothing was saved first.
      expect(writes.map((write) => write.method)).toEqual(['get'])
    })

    it('saves what is on screen first, because the PDF is made from the saved CV', async () => {
      const writes = setup()
      renderEditor()

      await userEvent.type(await screen.findByLabelText('A few lines about you'), '!')
      await userEvent.click(screen.getByRole('button', { name: 'Download PDF' }))

      await waitFor(() => expect(saveBlob).toHaveBeenCalledOnce())
      expect(writes.map((write) => write.method)).toEqual(['put', 'get'])
      expect(writes[0].body.data.summary).toBe('I build APIs.!')
    })

    it('does not make a PDF when the CV was changed somewhere else', async () => {
      const theirs = savedCv({ version: 3 })
      const writes = setup({
        onPut: (config) =>
          Promise.reject(
            httpError(config, 409, { code: 'cv_version_conflict', detail: 'x', current: theirs }),
          ),
      })
      renderEditor()

      await userEvent.type(await screen.findByLabelText('A few lines about you'), '!')
      await userEvent.click(screen.getByRole('button', { name: 'Download PDF' }))

      expect(await screen.findByRole('button', { name: 'Keep mine' })).toBeInTheDocument()
      expect(writes.map((write) => write.method)).toEqual(['put'])
      expect(saveBlob).not.toHaveBeenCalled()
    })

    it('shows why a PDF was refused', async () => {
      setup({
        pdf: (config) => {
          const error = new Error('refused')
          error.response = {
            status: 422,
            config,
            data: new Blob([
              JSON.stringify({ detail: 'This CV runs past 3 pages. Try the Compact template.' }),
            ]),
          }
          throw error
        },
      })
      renderEditor()

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      expect(
        await screen.findByText('This CV runs past 3 pages. Try the Compact template.'),
      ).toBeInTheDocument()
      expect(saveBlob).not.toHaveBeenCalled()
    })

    it('waits for a save already under way instead of starting a second one', async () => {
      let finishSave
      const writes = setup({
        onPut: (config, body) =>
          new Promise((resolve) => {
            finishSave = () =>
              resolve(ok(config, { ...savedCv(), version: body.version + 1, data: body.data }))
          }),
      })
      renderEditor()

      await userEvent.type(await screen.findByLabelText('A few lines about you'), '!')
      await userEvent.click(screen.getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(writes).toHaveLength(1))
      await userEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
      expect(writes).toHaveLength(1)
      finishSave()

      await waitFor(() => expect(saveBlob).toHaveBeenCalledOnce())
      expect(writes.map((write) => write.method)).toEqual(['put', 'get'])
    })
  })
})
