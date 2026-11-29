import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import JobDetailPage from './JobDetailPage'

const DESCRIPTION = 'Join the Platform team.\nYou will own services end to end.'

const detail = (extra = {}) => ({
  id: 'j-1',
  title: 'Software Engineer III',
  location: 'Lahore',
  work_mode: 'hybrid',
  job_type: 'full_time',
  level: 'senior',
  salary_min: 450_000,
  salary_max: 600_000,
  openings: 1,
  skills: ['React', 'FastAPI'],
  published_at: new Date(Date.now() - 3 * 86_400_000).toISOString(),
  expires_at: '2027-01-01T00:00:00Z',
  company: { id: 'c-1', name: 'Garner', domain: 'garner.com', logo_url: null },
  saved: false,
  status: 'open',
  description: DESCRIPTION,
  requirements: '3+ years of Python',
  ...extra,
})

function setup({ job = detail(), status = 200 } = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url })
    if (config.url === '/api/v1/jobs/j-1' && config.method === 'get') {
      if (status !== 200) {
        const error = new Error('Not found')
        error.response = { status, data: { detail: 'No such job' } }
        throw error
      }
      return ok(config, job)
    }
    return { data: null, status: 204, statusText: 'No Content', headers: {}, config }
  })
  return calls
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/jobs/j-1']}>
          <Routes>
            <Route path="/jobs/:jobId" element={<JobDetailPage />} />
            <Route path="/jobs" element={<p>Jobs board</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('JobDetailPage', () => {
  afterEach(() => restoreNetwork())

  it('shows the full posting and the company', async () => {
    setup()
    renderPage()

    expect(
      await screen.findByRole('heading', { name: 'Software Engineer III' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Actively hiring')).toBeInTheDocument()
    expect(screen.getByText('Garner · Lahore · Hybrid · Posted 3 days ago')).toBeInTheDocument()
    expect(screen.getByText('PKR 450–600k / month')).toBeInTheDocument()
    expect(screen.getByText('Senior')).toBeInTheDocument()
    expect(screen.getByText(/You will own services end to end/)).toBeInTheDocument()
    expect(screen.getByText('3+ years of Python')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'garner.com' })).toHaveAttribute(
      'href',
      'https://garner.com',
    )
    // No invented numbers: matching and referrals aren't built yet.
    expect(screen.queryByText(/Match/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Ask for a referral/)).not.toBeInTheDocument()
  })

  it('saves and unsaves from the header', async () => {
    const calls = setup()
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: /Save/ }))

    expect(screen.getByRole('button', { name: /Saved/ })).toHaveAttribute('aria-pressed', 'true')
    await waitFor(() =>
      expect(calls.some((c) => c.method === 'put' && c.url === '/api/v1/jobs/j-1/save')).toBe(true),
    )

    await userEvent.click(screen.getByRole('button', { name: /Saved/ }))

    await waitFor(() =>
      expect(calls.some((c) => c.method === 'delete' && c.url === '/api/v1/jobs/j-1/save')).toBe(
        true,
      ),
    )
  })

  it('makes a closed job clear', async () => {
    setup({ job: detail({ status: 'closed' }) })
    renderPage()

    expect(await screen.findByText('This job is no longer taking candidates.')).toBeInTheDocument()
    expect(screen.getByText('Closed')).toBeInTheDocument()
    expect(screen.queryByText('Actively hiring')).not.toBeInTheDocument()
  })

  it('explains a job that is not open, and links back to the board', async () => {
    setup({ status: 404 })
    renderPage()

    expect(await screen.findByText(/isn’t open any more/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Browse open jobs' }))
    expect(await screen.findByText('Jobs board')).toBeInTheDocument()
  })
})
