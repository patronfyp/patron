import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import CompanyJobPage from './CompanyJobPage'

const JOB_URL = '/api/v1/companies/me/jobs/j-1'

const JOB = {
  id: 'j-1',
  title: 'Backend Engineer',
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
  status: 'open',
  published_at: '2026-11-20T10:00:00Z',
  expires_at: '2026-12-20T10:00:00Z',
  closed_at: null,
  created_at: '2026-11-19T10:00:00Z',
  recommendation_count: 2,
}

const person = (id, name) => ({
  user_id: id,
  full_name: name,
  photo_url: null,
  avatar_url: null,
  headline: null,
  job_title: 'Engineer',
  employer_name: 'Garner',
  university: null,
})

const recommendation = (id, overrides = {}) => ({
  id,
  recommender: person('u-1', 'Sarah Chen'),
  candidate: person('u-2', 'Bob Khan'),
  relationship: 'professional',
  recommendation: 'Bob is a reliable engineer.',
  submitted_at: '2026-11-25T10:00:00Z',
  type: 'recommendation',
  reference_code: null,
  bonus_eligible: null,
  company_status: null,
  ...overrides,
})

function setup({
  job = JOB,
  jobStatus = 200,
  role = 'owner',
  recommendations = [],
  recStatus = 200,
  answerStatus = 200,
} = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, data: config.data })
    if (config.url === '/api/v1/companies/me') {
      return ok(config, { id: 'c-1', name: 'Garner', my_role: role })
    }
    if (config.url === JOB_URL && config.method === 'get') {
      if (jobStatus !== 200) {
        const error = new Error('Not found')
        error.response = { status: jobStatus, data: {} }
        throw error
      }
      return ok(config, job)
    }
    if (config.url === `${JOB_URL}/recommendations` && config.method === 'get') {
      if (recStatus !== 200) {
        const error = new Error('failed')
        error.response = { status: recStatus, data: {} }
        throw error
      }
      const { limit = 20, offset = 0 } = config.params ?? {}
      return ok(config, {
        items: recommendations.slice(offset, offset + limit),
        total: recommendations.length,
      })
    }
    if (config.url.match(/\/recommendations\/(.+)\/response$/) && config.method === 'put') {
      if (answerStatus !== 200) {
        const error = new Error('failed')
        error.response = { status: answerStatus, data: {} }
        throw error
      }
      const id = config.url.match(/\/recommendations\/(.+)\/response$/)[1]
      const body = JSON.parse(config.data)
      const item = recommendations.find((r) => r.id === id)
      item.company_status = body.status
      return ok(config, item)
    }
    return ok(config, {})
  })
  return calls
}

function renderPage(path = '/company/jobs/j-1') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/company/jobs/:jobId" element={<CompanyJobPage />} />
            <Route path="/company/jobs" element={<p>Company jobs list</p>} />
            <Route path="/company/jobs/:jobId/edit" element={<p>Edit job page</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('CompanyJobPage', () => {
  afterEach(() => restoreNetwork())

  it('shows the job, its status, and the recommendation count', async () => {
    setup()
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText('Open')).toBeInTheDocument()
    expect(screen.getByText('Recommendations (2)')).toBeInTheDocument()
  })

  it('offers Edit job to an owner', async () => {
    setup({ role: 'owner' })
    renderPage()

    expect(await screen.findByRole('button', { name: 'Edit job' })).toBeInTheDocument()
  })

  it('hides Edit job from an interviewer', async () => {
    setup({ role: 'interviewer' })
    renderPage()

    await screen.findByRole('heading', { name: 'Backend Engineer' })
    expect(screen.queryByRole('button', { name: 'Edit job' })).not.toBeInTheDocument()
  })

  it('opens the edit page', async () => {
    const user = userEvent.setup()
    setup()
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Edit job' }))

    expect(await screen.findByText('Edit job page')).toBeInTheDocument()
  })

  it('shows a card for each recommendation, with the relationship and date', async () => {
    setup({ recommendations: [recommendation('r-1')] })
    renderPage()

    expect(await screen.findByText('Sarah Chen')).toBeInTheDocument()
    expect(screen.getByText('Professional')).toBeInTheDocument()
    const card = screen.getByText('Bob is a reliable engineer.').closest('article')
    expect(within(card).getByRole('link', { name: 'Bob Khan' })).toHaveAttribute(
      'href',
      '/profile/u-2',
    )
    expect(within(card).getByText('25 Nov 2026')).toBeInTheDocument()
  })

  it('says so when there are none yet', async () => {
    setup({ job: { ...JOB, recommendation_count: 0 } })
    renderPage()

    expect(await screen.findByText('No recommendations yet.')).toBeInTheDocument()
  })

  it('loads more a page at a time', async () => {
    const user = userEvent.setup()
    const recommendations = Array.from({ length: 25 }, (_, i) =>
      recommendation(`r-${i}`, { candidate: person(`c-${i}`, `Candidate ${i}`) }),
    )
    setup({ job: { ...JOB, recommendation_count: 25 }, recommendations })
    renderPage()

    await screen.findByText('Candidate 19')
    expect(screen.queryByText('Candidate 20')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Load more' }))

    expect(await screen.findByText('Candidate 24')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Load more' })).not.toBeInTheDocument()
  })

  it('shows an error with a retry when the recommendations fail to load', async () => {
    setup({ recStatus: 500 })
    renderPage()

    expect(await screen.findByText('Could not load the recommendations.')).toBeInTheDocument()
  })

  it('shows a referral card with the verified-employee badge, bonus flag, and reference code', async () => {
    setup({
      recommendations: [
        recommendation('r-1', {
          type: 'employee_referral',
          reference_code: 'REF-abc123',
          bonus_eligible: true,
        }),
      ],
    })
    renderPage()

    const card = await screen.findByText('Bob is a reliable engineer.')
    const article = card.closest('article')
    expect(within(article).getByText('Referral')).toBeInTheDocument()
    expect(within(article).getByText('Verified employee')).toBeInTheDocument()
    expect(within(article).getByText('Bonus eligible')).toBeInTheDocument()
    expect(within(article).getByText('REF-abc123')).toBeInTheDocument()
  })

  it('answers a recommendation and shows the resulting status', async () => {
    const user = userEvent.setup()
    const calls = setup({ recommendations: [recommendation('r-1')] })
    renderPage()

    const article = (await screen.findByText('Sarah Chen')).closest('article')
    await user.click(within(article).getByRole('button', { name: 'Shortlist' }))

    expect(await within(article).findByText('Shortlisted')).toBeInTheDocument()
    const answerCall = calls.find((call) => call.url === `${JOB_URL}/recommendations/r-1/response`)
    expect(answerCall.method).toBe('put')
    expect(JSON.parse(answerCall.data)).toEqual({ status: 'shortlisted' })
  })

  it('hides the response buttons from an interviewer', async () => {
    setup({ role: 'interviewer', recommendations: [recommendation('r-1')] })
    renderPage()

    const article = (await screen.findByText('Sarah Chen')).closest('article')
    expect(within(article).queryByRole('button', { name: 'Reviewed' })).not.toBeInTheDocument()
    expect(within(article).queryByRole('button', { name: 'Shortlist' })).not.toBeInTheDocument()
    expect(within(article).queryByRole('button', { name: 'Reject' })).not.toBeInTheDocument()
  })

  it('shows a friendly message for a job that is not yours', async () => {
    const user = userEvent.setup()
    setup({ jobStatus: 404 })
    renderPage()

    expect(await screen.findByText('Couldn’t find that job.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /company’s jobs/ }))

    expect(await screen.findByText('Company jobs list')).toBeInTheDocument()
  })
})
