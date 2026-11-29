import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import CompanyPage from './CompanyPage'

const COMPANY = {
  id: 'c-1',
  name: 'Garner',
  domain: 'garner.com',
  size: '1000+',
  industry: 'fintech',
  headquarters: 'Lahore, Pakistan',
  logo_url: null,
  verified_at: '2026-11-01T10:00:00Z',
}

const card = (id, title) => ({
  id,
  title,
  location: 'Lahore',
  work_mode: 'hybrid',
  job_type: 'full_time',
  level: 'mid',
  salary_min: null,
  salary_max: null,
  openings: 1,
  skills: [],
  published_at: new Date().toISOString(),
  expires_at: '2027-01-01T00:00:00Z',
  company: { id: 'c-1', name: 'Garner', domain: 'garner.com', logo_url: null },
  saved: false,
  status: 'open',
})

function setup({ jobs = [], found = true } = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ url: config.url, params: config.params })
    if (config.url === '/api/v1/companies/c-1') {
      if (!found) {
        const error = new Error('Not found')
        error.response = { status: 404, data: {} }
        throw error
      }
      return ok(config, COMPANY)
    }
    if (config.url === '/api/v1/jobs') return ok(config, { items: jobs, total: jobs.length })
    return ok(config, {})
  })
  return calls
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/companies/c-1']}>
          <Routes>
            <Route path="/companies/:companyId" element={<CompanyPage />} />
            <Route path="/jobs" element={<p>Jobs board</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('CompanyPage', () => {
  afterEach(() => restoreNetwork())

  it('shows who the company is and its open roles', async () => {
    const calls = setup({ jobs: [card('j-1', 'Backend Engineer'), card('j-2', 'Designer')] })
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Garner' })).toBeInTheDocument()
    expect(screen.getByText('Verified company')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'garner.com' })).toHaveAttribute(
      'href',
      'https://garner.com',
    )
    expect(screen.getByText('Fintech')).toBeInTheDocument()
    expect(screen.getByText('1,000+ employees')).toBeInTheDocument()
    expect(screen.getByText('Lahore, Pakistan')).toBeInTheDocument()

    const roles = screen.getByRole('region', { name: 'Open roles' })
    expect(await within(roles).findByText('Backend Engineer')).toBeInTheDocument()
    expect(within(roles).getByText('2 open roles')).toBeInTheDocument()
    const search = calls.find((call) => call.url === '/api/v1/jobs')
    expect(search.params.company_id).toBe('c-1')
  })

  it('says so when the company has no open roles', async () => {
    setup()
    renderPage()

    expect(await screen.findByText('Garner has no open roles right now.')).toBeInTheDocument()
  })

  it('explains an unknown company and links back to the board', async () => {
    setup({ found: false })
    renderPage()

    expect(await screen.findByText('We couldn’t find that company.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Browse open jobs' }))
    expect(await screen.findByText('Jobs board')).toBeInTheDocument()
  })
})
