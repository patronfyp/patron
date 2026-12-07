import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import JobEditorPage from './JobEditorPage'

const JOBS_URL = '/api/v1/companies/me/jobs'
const DESCRIPTION = 'Build and run the APIs behind our payments product, with a small team.'

const saved = (extra = {}) => ({
  id: 'j-1',
  title: 'Backend Engineer',
  location: 'Lahore',
  work_mode: 'on_site',
  salary_min: null,
  salary_max: null,
  openings: 1,
  description: null,
  requirements: null,
  job_type: null,
  level: null,
  skills: [],
  status: 'draft',
  published_at: null,
  expires_at: null,
  closed_at: null,
  created_at: '2026-11-19T10:00:00Z',
  ...extra,
})

/** A fake API: the company, one saved job, AI status, and every write recorded. */
function setup({ role = 'owner', job = saved(), aiAvailable = true, aiDraft = null } = {}) {
  const writes = []
  fakeNetwork((config) => {
    if (config.url === '/api/v1/companies/me') {
      return ok(config, { id: 'c-1', name: 'Garner', my_role: role })
    }
    if (config.method === 'get' && config.url === `${JOBS_URL}/${job.id}`) return ok(config, job)
    if (config.method === 'get' && config.url === '/api/v1/ai/status') {
      return ok(config, { available: aiAvailable })
    }
    if (config.method === 'post' && config.url === `${JOBS_URL}/ai/description`) {
      const body = JSON.parse(config.data)
      writes.push({ method: config.method, url: config.url, body })
      if (!aiDraft) {
        const error = new Error('unavailable')
        error.response = { status: 503, data: { detail: 'AI is unavailable right now.' } }
        throw error
      }
      return ok(config, aiDraft)
    }
    if (config.method !== 'get') {
      const body = config.data ? JSON.parse(config.data) : {}
      writes.push({ method: config.method, url: config.url, body })
      return ok(config, { ...job, ...body })
    }
    return ok(config, {})
  })
  return writes
}

function renderAt(path) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/company/jobs" element={<p>Jobs list</p>} />
            <Route path="/company/jobs/new" element={<JobEditorPage />} />
            <Route path="/company/jobs/:jobId/edit" element={<JobEditorPage />} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

async function fillBasics() {
  await userEvent.type(await screen.findByLabelText('Job title'), 'Backend Engineer')
  await userEvent.type(screen.getByLabelText('Location'), 'Lahore')
}

async function pick(label, option) {
  await userEvent.click(screen.getByLabelText(label))
  await userEvent.click(await screen.findByTitle(option))
}

describe('JobEditorPage', () => {
  afterEach(() => restoreNetwork())

  it('saves a half-done draft with only what was filled in', async () => {
    const writes = setup()
    renderAt('/company/jobs/new')
    await fillBasics()

    await userEvent.click(screen.getByRole('button', { name: 'Save draft' }))

    expect(await screen.findByText('Jobs list')).toBeInTheDocument()
    expect(writes).toEqual([
      {
        method: 'post',
        url: JOBS_URL,
        body: {
          title: 'Backend Engineer',
          location: 'Lahore',
          work_mode: 'on_site',
          openings: 1,
          skills: [],
          referral_bonus: false,
        },
      },
    ])
  })

  it('needs the full posting before publishing, and sends nothing until then', async () => {
    const writes = setup()
    renderAt('/company/jobs/new')
    await fillBasics()

    await userEvent.click(screen.getByRole('button', { name: 'Save and publish' }))

    expect(await screen.findByText('Pick a job type to publish')).toBeInTheDocument()
    expect(screen.getByText('Pick a level to publish')).toBeInTheDocument()
    expect(screen.getByText('Write at least 50 characters to publish')).toBeInTheDocument()
    expect(writes).toEqual([])
  })

  it('saves the draft, then publishes it for the days picked', async () => {
    const writes = setup()
    renderAt('/company/jobs/new')
    await fillBasics()
    await pick('Job type', 'Full-time')
    await pick('Level', 'Senior')
    await userEvent.type(screen.getByLabelText('Description'), DESCRIPTION)

    await userEvent.click(screen.getByRole('button', { name: 'Save and publish' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Publish' }))

    expect(await screen.findByText('Jobs list')).toBeInTheDocument()
    expect(writes[0]).toMatchObject({
      method: 'post',
      url: JOBS_URL,
      body: { job_type: 'full_time', level: 'senior', description: DESCRIPTION },
    })
    expect(writes[1]).toEqual({
      method: 'post',
      url: `${JOBS_URL}/j-1/publish`,
      body: { open_days: 30 },
    })
  })

  it('edits an open job and clears an emptied optional field', async () => {
    const writes = setup({
      job: saved({
        status: 'open',
        job_type: 'full_time',
        level: 'mid',
        description: DESCRIPTION,
        requirements: '3 years of Python',
      }),
    })
    renderAt('/company/jobs/j-1/edit')

    const requirements = await screen.findByLabelText('Requirements')
    expect(screen.getByText('Open')).toBeInTheDocument()
    await userEvent.clear(requirements)
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0].method).toBe('patch')
    expect(writes[0].url).toBe(`${JOBS_URL}/j-1`)
    expect(writes[0].body.requirements).toBeNull()
  })

  it('shows interviewers the job read-only', async () => {
    setup({ role: 'interviewer' })
    renderAt('/company/jobs/j-1/edit')

    expect(await screen.findByLabelText('Job title')).toBeDisabled()
    expect(screen.getByText(/Interviewers can see jobs/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Save/ })).not.toBeInTheDocument()
  })

  it('tells interviewers they cannot post a job', async () => {
    setup({ role: 'interviewer' })
    renderAt('/company/jobs/new')

    expect(await screen.findByText(/Interviewers can’t post jobs/)).toBeInTheDocument()
  })

  describe('Write with AI', () => {
    const DRAFT = { description: DESCRIPTION, requirements: '3+ years of Python.' }

    it('is disabled until a title is typed', async () => {
      setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')

      expect(await screen.findByRole('button', { name: 'Write with AI' })).toBeDisabled()

      await userEvent.type(screen.getByLabelText('Job title'), 'Backend Engineer')

      expect(screen.getByRole('button', { name: 'Write with AI' })).toBeEnabled()
    })

    it('fills the description and requirements from the basics', async () => {
      const writes = setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')
      await fillBasics()
      await pick('Job type', 'Full-time')
      await pick('Level', 'Senior')

      await userEvent.click(screen.getByRole('button', { name: 'Write with AI' }))

      expect(await screen.findByLabelText('Description')).toHaveValue(DESCRIPTION)
      expect(screen.getByLabelText('Requirements')).toHaveValue('3+ years of Python.')
      expect(writes.find((w) => w.url === `${JOBS_URL}/ai/description`).body).toEqual({
        title: 'Backend Engineer',
        job_type: 'full_time',
        level: 'senior',
        work_mode: 'on_site',
        skills: [],
      })
    })

    it('is disabled, with a tooltip, when AI is not configured', async () => {
      setup({ aiAvailable: false })
      renderAt('/company/jobs/new')
      await userEvent.type(await screen.findByLabelText('Job title'), 'Backend Engineer')

      expect(screen.getByRole('button', { name: 'Write with AI' })).toBeDisabled()
    })

    it('shows the server error when AI fails', async () => {
      setup({ aiDraft: null })
      renderAt('/company/jobs/new')
      await fillBasics()

      await userEvent.click(screen.getByRole('button', { name: 'Write with AI' }))

      expect(await screen.findByText('AI is unavailable right now.')).toBeInTheDocument()
      expect(screen.getByLabelText('Description')).toHaveValue('')
    })

    it('asks before replacing a description the recruiter already typed', async () => {
      const writes = setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')
      await fillBasics()
      await userEvent.type(screen.getByLabelText('Description'), 'My own draft so far.')

      await userEvent.click(screen.getByRole('button', { name: 'Write with AI' }))

      expect((await screen.findAllByText('Replace what you’ve written?')).length).toBeGreaterThan(0)
      expect(writes.find((w) => w.url === `${JOBS_URL}/ai/description`)).toBeUndefined()

      await userEvent.click(screen.getByRole('button', { name: 'Replace' }))

      expect(await screen.findByLabelText('Description')).toHaveValue(DESCRIPTION)
    })
  })
})
