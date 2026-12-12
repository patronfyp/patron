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
function setup({
  role = 'owner',
  job = saved(),
  aiAvailable = true,
  aiDraft = null,
  conflict = null,
} = {}) {
  const writes = []
  fakeNetwork((config) => {
    if (config.url === '/api/v1/companies/me') {
      return ok(config, { id: 'c-1', name: 'Garner', logo_url: null, my_role: role })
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
    if (config.method === 'post' && config.url === JOBS_URL && conflict) {
      const error = new Error('conflict')
      error.response = { status: 409, data: conflict }
      throw error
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

const continueStep = () => userEvent.click(screen.getByRole('button', { name: 'Continue' }))

/** The AI status query resolves a tick after the button appears. */
async function writeWithAiButton() {
  const button = await screen.findByRole('button', { name: 'Write with AI' })
  await waitFor(() => expect(button).toBeEnabled())
  return button
}

describe('JobEditorPage', () => {
  afterEach(() => restoreNetwork())

  it('saves a draft as the recruiter moves through the steps (#226)', async () => {
    const writes = setup()
    renderAt('/company/jobs/new')
    await fillBasics()

    await continueStep()

    expect(await screen.findByText('Step 2 of 4 · The posting')).toBeInTheDocument()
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

    await continueStep() // posting -> skills and pay, saves again (no new fields yet)
    expect(await screen.findByText('Step 3 of 4 · Skills and pay')).toBeInTheDocument()
    expect(writes).toHaveLength(2)
    expect(writes[1].method).toBe('patch')
    expect(writes[1].url).toBe(`${JOBS_URL}/j-1`)
  })

  it('never loses what was typed when the recruiter goes Back', async () => {
    setup()
    renderAt('/company/jobs/new')
    await fillBasics()
    await continueStep()

    await userEvent.click(screen.getByRole('button', { name: 'Back' }))

    expect(await screen.findByLabelText('Job title')).toHaveValue('Backend Engineer')
    expect(screen.getByLabelText('Location')).toHaveValue('Lahore')
  })

  it('lists what a draft still needs before it can publish, with a link to the step', async () => {
    setup()
    renderAt('/company/jobs/new')
    await fillBasics()
    await continueStep() // role -> posting
    await continueStep() // posting -> skills and pay
    await continueStep() // skills and pay -> review

    expect(await screen.findByText('Step 4 of 4 · Review')).toBeInTheDocument()
    expect(screen.getByText('Pick a job type')).toBeInTheDocument()
    expect(screen.getByText('Pick a level')).toBeInTheDocument()
    expect(screen.getByText('Write at least 50 characters for the description')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Publish' })).toBeDisabled()

    await userEvent.click(
      within(screen.getByText('Pick a job type').closest('li')).getByRole('button'),
    )

    expect(await screen.findByText('Step 1 of 4 · The role')).toBeInTheDocument()
  })

  it('shows the preview as the job page would, and enables Publish once nothing is missing', async () => {
    setup()
    renderAt('/company/jobs/new')
    await fillBasics()
    await pick('Job type', 'Full-time')
    await pick('Level', 'Senior')
    await continueStep()
    await userEvent.type(screen.getByLabelText('Description'), DESCRIPTION)
    await continueStep()
    await continueStep()

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText('About the role')).toBeInTheDocument()
    expect(screen.getByText(DESCRIPTION)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Publish' })).toBeEnabled()
  })

  it('publishes for the days picked, once the checklist is done', async () => {
    const writes = setup()
    renderAt('/company/jobs/new')
    await fillBasics()
    await pick('Job type', 'Full-time')
    await pick('Level', 'Senior')
    await continueStep()
    await userEvent.type(screen.getByLabelText('Description'), DESCRIPTION)
    await continueStep()
    await continueStep()

    const publishButton = screen.getByRole('button', { name: 'Publish' })
    await waitFor(() => expect(publishButton).toBeEnabled())
    await userEvent.click(publishButton)
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Publish' }))

    expect(await screen.findByText('Jobs list')).toBeInTheDocument()
    expect(writes.at(-1)).toEqual({
      method: 'post',
      url: `${JOBS_URL}/j-1/publish`,
      body: { open_days: 30 },
    })
  })

  it('refuses a duplicate with a pointer to the existing job', async () => {
    setup({
      conflict: {
        detail: 'Your company already has a draft with this title and location.',
        code: 'conflict',
        existing_job_id: 'j-9',
      },
    })
    renderAt('/company/jobs/new')
    await fillBasics()

    await continueStep()

    expect(await screen.findByText(/already has a draft/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open it' })).toHaveAttribute(
      'href',
      '/company/jobs/j-9',
    )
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

    expect(await screen.findByText('Open')).toBeInTheDocument()
    await continueStep() // role -> posting

    const requirements = await screen.findByLabelText('Requirements')
    await userEvent.clear(requirements)
    await continueStep() // posting -> skills and pay
    await continueStep() // skills and pay -> review
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('Jobs list')).toBeInTheDocument()
    const requirementsWrite = writes.find((w) => w.body.requirements === null)
    expect(requirementsWrite).toBeDefined()
    expect(requirementsWrite.method).toBe('patch')
    expect(requirementsWrite.url).toBe(`${JOBS_URL}/j-1`)
  })

  it('keeps the full posting required while editing an already-published job', async () => {
    setup({
      job: saved({ status: 'open', job_type: 'full_time', level: 'mid', description: DESCRIPTION }),
    })
    renderAt('/company/jobs/j-1/edit')
    await screen.findByLabelText('Job title')

    await continueStep() // role -> posting
    await userEvent.clear(await screen.findByLabelText('Description'))

    await continueStep()

    expect(await screen.findByText(`Write at least 50 characters`)).toBeInTheDocument()
  })

  it('shows interviewers the whole posting, read-only', async () => {
    setup({
      role: 'interviewer',
      job: saved({ job_type: 'full_time', level: 'mid', description: DESCRIPTION }),
    })
    renderAt('/company/jobs/j-1/edit')

    expect(await screen.findByLabelText('Job title')).toBeDisabled()
    expect(screen.getByLabelText('Description')).toBeDisabled()
    expect(screen.getByLabelText('Skills')).toBeDisabled()
    expect(screen.getByText(/Interviewers can see jobs/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Save|Continue|Publish/ })).not.toBeInTheDocument()
  })

  it('tells interviewers they cannot post a job', async () => {
    setup({ role: 'interviewer' })
    renderAt('/company/jobs/new')

    expect(await screen.findByText(/Interviewers can’t post jobs/)).toBeInTheDocument()
  })

  it('can be driven end to end with the keyboard alone', async () => {
    setup()
    renderAt('/company/jobs/new')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Job title'), 'Backend Engineer')
    await user.type(screen.getByLabelText('Location'), 'Lahore')
    await user.tab({ shift: false })

    const continueButton = screen.getByRole('button', { name: 'Continue' })
    continueButton.focus()
    await user.keyboard('{Enter}')

    expect(await screen.findByText('Step 2 of 4 · The posting')).toBeInTheDocument()
  })

  describe('Write with AI', () => {
    const DRAFT = { description: DESCRIPTION, requirements: '3+ years of Python.' }

    it('is available once a title has been set (#226)', async () => {
      setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')
      await fillBasics()
      await continueStep()

      await writeWithAiButton()
    })

    it('fills the description and requirements from the basics', async () => {
      const writes = setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')
      await fillBasics()
      await pick('Job type', 'Full-time')
      await pick('Level', 'Senior')
      await continueStep()

      await userEvent.click(await writeWithAiButton())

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
      await fillBasics()
      await continueStep()

      expect(screen.getByRole('button', { name: 'Write with AI' })).toBeDisabled()
    })

    it('shows the server error when AI fails', async () => {
      setup({ aiDraft: null })
      renderAt('/company/jobs/new')
      await fillBasics()
      await continueStep()

      await userEvent.click(await writeWithAiButton())

      expect(await screen.findByText('AI is unavailable right now.')).toBeInTheDocument()
      expect(screen.getByLabelText('Description')).toHaveValue('')
    })

    it('asks before replacing a description the recruiter already typed', async () => {
      const writes = setup({ aiDraft: DRAFT })
      renderAt('/company/jobs/new')
      await fillBasics()
      await continueStep()
      await userEvent.type(screen.getByLabelText('Description'), 'My own draft so far.')

      await userEvent.click(await writeWithAiButton())

      expect((await screen.findAllByText('Replace what you’ve written?')).length).toBeGreaterThan(0)
      expect(writes.find((w) => w.url === `${JOBS_URL}/ai/description`)).toBeUndefined()

      await userEvent.click(screen.getByRole('button', { name: 'Replace' }))

      expect(await screen.findByLabelText('Description')).toHaveValue(DESCRIPTION)
    })
  })
})
