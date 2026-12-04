import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import CompanyJobsPage from './CompanyJobsPage'

function renderWithRoutes(path = '/company/jobs') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/company/jobs" element={<CompanyJobsPage />} />
            <Route path="/company/jobs/:jobId" element={<p>Job overview page</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

const JOBS_URL = '/api/v1/companies/me/jobs'

const job = (id, title, status, extra = {}) => ({
  id,
  title,
  location: 'Lahore',
  work_mode: 'hybrid',
  salary_min: null,
  salary_max: null,
  openings: 2,
  description: null,
  requirements: null,
  job_type: 'full_time',
  level: 'mid',
  skills: [],
  status,
  published_at: status === 'draft' ? null : '2026-11-20T10:00:00Z',
  expires_at: status === 'draft' ? null : '2026-12-20T10:00:00Z',
  closed_at: status === 'closed' ? '2026-11-25T10:00:00Z' : null,
  created_at: '2026-11-19T10:00:00Z',
  recommendation_count: 0,
  ...extra,
})

/** A fake API: the company, its jobs (filtered and paged), and a call log. */
function setup({ jobs = [], role = 'owner', company = true } = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, params: config.params, data: config.data })
    if (config.url === '/api/v1/companies/me') {
      if (!company) {
        const error = new Error('Not found')
        error.response = { status: 404, data: {} }
        throw error
      }
      return ok(config, { id: 'c-1', name: 'Garner', my_role: role })
    }
    if (config.url === JOBS_URL && config.method === 'get') {
      const { status, limit = 20, offset = 0 } = config.params ?? {}
      const matching = jobs.filter((item) => !status || item.status === status)
      return ok(config, { items: matching.slice(offset, offset + limit), total: matching.length })
    }
    return ok(config, job('j-1', 'Backend Engineer', 'open'))
  })
  return calls
}

function renderPage(path = '/company/jobs') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <CompanyJobsPage />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('CompanyJobsPage', () => {
  afterEach(() => restoreNetwork())

  it('lists the jobs with their status, openings and dates', async () => {
    setup({
      jobs: [job('j-1', 'Backend Engineer', 'open'), job('j-2', 'Designer', 'draft')],
    })
    renderPage()

    const row = (await screen.findByText('Backend Engineer')).closest('tr')
    expect(within(row).getByText('Open')).toBeInTheDocument()
    expect(within(row).getByText('2')).toBeInTheDocument()
    expect(within(row).getByText('20 Nov 2026')).toBeInTheDocument()
    expect(within(row).getByText('Lahore · Hybrid · Mid-level · Full-time')).toBeInTheDocument()
    const draft = screen.getByText('Designer').closest('tr')
    expect(within(draft).getByText('Draft')).toBeInTheDocument()
    expect(within(draft).getAllByText('—')).toHaveLength(2)
  })

  it('filters by status', async () => {
    const calls = setup({
      jobs: [job('j-1', 'Backend Engineer', 'open'), job('j-2', 'Designer', 'closed')],
    })
    renderPage()
    await screen.findByText('Designer')

    await userEvent.click(screen.getByText('Closed', { selector: '.ant-segmented-item-label' }))

    await waitFor(() => expect(screen.queryByText('Backend Engineer')).not.toBeInTheDocument())
    expect(screen.getByText('Designer')).toBeInTheDocument()
    expect(calls.some((call) => call.params?.status === 'closed')).toBe(true)
  })

  it('loads more a page at a time', async () => {
    const jobs = Array.from({ length: 25 }, (_, index) =>
      job(`j-${index}`, `Role ${index}`, 'open'),
    )
    setup({ jobs })
    renderPage()
    await screen.findByText('Role 19')
    expect(screen.queryByText('Role 20')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Load more' }))

    expect(await screen.findByText('Role 24')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Load more' })).not.toBeInTheDocument()
  })

  it('says so when there are no jobs', async () => {
    setup()
    renderPage()

    expect(await screen.findByText(/No jobs yet/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Post a job/ })).toBeInTheDocument()
  })

  it('closes a job after asking', async () => {
    const calls = setup({ jobs: [job('j-1', 'Backend Engineer', 'open')] })
    renderPage()

    await userEvent.click(
      await screen.findByRole('button', { name: 'Actions for Backend Engineer' }),
    )
    await userEvent.click(await screen.findByText('Close'))
    await userEvent.click(await screen.findByRole('button', { name: 'Close job' }))

    await waitFor(() =>
      expect(calls.some((c) => c.method === 'post' && c.url === `${JOBS_URL}/j-1/close`)).toBe(
        true,
      ),
    )
  })

  it('publishes a draft for the days picked', async () => {
    const calls = setup({ jobs: [job('j-2', 'Designer', 'draft')] })
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Actions for Designer' }))
    await userEvent.click(await screen.findByText('Publish'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('30 days')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Publish' }))

    await waitFor(() => {
      const publish = calls.find((c) => c.url === `${JOBS_URL}/j-2/publish`)
      expect(JSON.parse(publish.data)).toEqual({ open_days: 30 })
    })
  })

  it('shows interviewers the list without actions', async () => {
    setup({ jobs: [job('j-1', 'Backend Engineer', 'open')], role: 'interviewer' })
    renderPage()

    await screen.findByText('Backend Engineer')
    expect(screen.getByText(/Interviewers can see the jobs/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Post a job/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Actions for/ })).not.toBeInTheDocument()
  })

  it('shows the recommendation count, and opens the overview page for everyone', async () => {
    const user = userEvent.setup()
    setup({
      jobs: [job('j-1', 'Backend Engineer', 'open', { recommendation_count: 3 })],
      role: 'interviewer',
    })
    renderWithRoutes()

    const row = (await screen.findByText('Backend Engineer')).closest('tr')
    expect(within(row).getByText('3')).toBeInTheDocument()

    await user.click(screen.getByText('Backend Engineer'))

    expect(await screen.findByText('Job overview page')).toBeInTheDocument()
  })

  it('asks people outside a company to join one first', async () => {
    setup({ company: false })
    renderPage()

    expect(await screen.findByText(/Join or create your company/)).toBeInTheDocument()
  })
})
