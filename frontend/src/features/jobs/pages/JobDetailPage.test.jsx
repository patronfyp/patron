import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { useAuthStore } from '@/features/auth'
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

function setup({
  job = detail(),
  status = 200,
  connections = [],
  matchStatus = 200,
  match = null,
} = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, data: config.data })
    if (config.url === '/api/v1/jobs/j-1' && config.method === 'get') {
      if (status !== 200) {
        const error = new Error('Not found')
        error.response = { status, data: { detail: 'No such job' } }
        throw error
      }
      return ok(config, job)
    }
    if (config.url === '/api/v1/jobs/j-1/match' && config.method === 'get') {
      if (matchStatus !== 200) {
        const error = new Error('over the limit')
        error.response = { status: matchStatus, data: { detail: 'Over the AI limit' } }
        throw error
      }
      return ok(config, match)
    }
    if (config.url === '/api/v1/referrals/options') {
      return ok(config, { accepts_referrals: true, can_refer: false, referrers: [] })
    }
    if (config.url === '/api/v1/connections' && config.method === 'get') {
      return ok(config, { items: connections, total: connections.length })
    }
    if (config.url === '/api/v1/recommendations/suggestions' && config.method === 'get') {
      const items = connections.map((entry) => ({
        ...entry,
        score: 0,
        best_fit: false,
        reasons: [],
      }))
      return ok(config, { items, total: items.length })
    }
    if (config.url === '/api/v1/recommendations/requests' && config.method === 'post') {
      return ok(config, { id: 'r-1' })
    }
    if (config.url === '/api/v1/recommendations' && config.method === 'post') {
      return ok(config, { id: 'r-2' })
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
            <Route path="/recommendations" element={<p>My recommendations</p>} />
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

  describe('Ask for a recommendation', () => {
    const BOB = {
      user_id: 'u-bob',
      full_name: 'Bob Khan',
      photo_url: null,
      avatar_url: null,
      headline: null,
      job_title: 'Engineer',
      employer_name: 'Garner',
      university: null,
    }

    afterEach(() => useAuthStore.setState({ user: null }))

    it('offers it to a candidate on an open job', async () => {
      useAuthStore.setState({ user: { id: 'u-1', roles: ['candidate'] } })
      setup()
      renderPage()

      expect(
        await screen.findByRole('button', { name: 'Ask for a recommendation' }),
      ).toBeInTheDocument()
    })

    it('hides it from a non-candidate', async () => {
      useAuthStore.setState({ user: { id: 'u-1', roles: ['recruiter'] } })
      setup()
      renderPage()

      await screen.findByRole('heading', { name: 'Software Engineer III' })
      expect(
        screen.queryByRole('button', { name: 'Ask for a recommendation' }),
      ).not.toBeInTheDocument()
    })

    it('hides it once the job is closed', async () => {
      useAuthStore.setState({ user: { id: 'u-1', roles: ['candidate'] } })
      setup({ job: detail({ status: 'closed' }) })
      renderPage()

      await screen.findByText('This job is no longer taking candidates.')
      expect(
        screen.queryByRole('button', { name: 'Ask for a recommendation' }),
      ).not.toBeInTheDocument()
    })

    it('picks a connection, writes a note, and sends the request', async () => {
      const user = userEvent.setup()
      useAuthStore.setState({ user: { id: 'u-1', roles: ['candidate'] } })
      const calls = setup({ connections: [{ person: BOB, connection_type: 'professional' }] })
      renderPage()

      await user.click(await screen.findByRole('button', { name: 'Ask for a recommendation' }))
      await user.click(await screen.findByText('Bob Khan'))
      await user.type(screen.getByLabelText(/Add a note/), 'Please help!')
      await user.click(screen.getByRole('button', { name: 'Send request' }))

      await waitFor(() =>
        expect(
          calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/requests'),
        ).toBe(true),
      )
      const sent = calls.find((c) => c.url === '/api/v1/recommendations/requests')
      expect(JSON.parse(sent.data)).toEqual({
        job_id: 'j-1',
        endorser_id: 'u-bob',
        note: 'Please help!',
      })
      expect(await screen.findByText('Request sent')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'View your requests' }))
      expect(await screen.findByText('My recommendations')).toBeInTheDocument()
    })
  })

  describe('Recommend someone', () => {
    const BOB = {
      user_id: 'u-bob',
      full_name: 'Bob Khan',
      photo_url: null,
      avatar_url: null,
      headline: null,
      job_title: 'Engineer',
      employer_name: 'Garner',
      university: null,
    }

    afterEach(() => useAuthStore.setState({ user: null }))

    it('offers it to anyone signed in, on an open job', async () => {
      useAuthStore.setState({ user: { id: 'u-1', roles: ['recruiter'] } })
      setup()
      renderPage()

      expect(await screen.findByRole('button', { name: 'Recommend someone' })).toBeInTheDocument()
    })

    it('hides it once the job is closed', async () => {
      useAuthStore.setState({ user: { id: 'u-1', roles: ['candidate'] } })
      setup({ job: detail({ status: 'closed' }) })
      renderPage()

      await screen.findByText('This job is no longer taking candidates.')
      expect(screen.queryByRole('button', { name: 'Recommend someone' })).not.toBeInTheDocument()
    })

    it('picks a connection, writes it up, and sends it for consent', async () => {
      const user = userEvent.setup()
      useAuthStore.setState({ user: { id: 'u-1', roles: ['candidate'] } })
      const calls = setup({ connections: [{ person: BOB, connection_type: 'professional' }] })
      renderPage()

      await user.click(await screen.findByRole('button', { name: 'Recommend someone' }))
      await user.click(await screen.findByText('Bob Khan'))
      await user.type(
        screen.getByLabelText('Write your recommendation'),
        'Bob is a reliable engineer who ships on time and owns problems end to end.',
      )
      await user.click(screen.getByRole('button', { name: 'Send for consent' }))

      await waitFor(() =>
        expect(calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations')).toBe(
          true,
        ),
      )
      const sent = calls.find((c) => c.method === 'post' && c.url === '/api/v1/recommendations')
      expect(JSON.parse(sent.data)).toEqual({
        job_id: 'j-1',
        candidate_id: 'u-bob',
        recommendation:
          'Bob is a reliable engineer who ships on time and owns problems end to end.',
      })
      expect(await screen.findByText('Sent for their consent')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'View your recommendations' }))
      expect(await screen.findByText('My recommendations')).toBeInTheDocument()
    })
  })

  describe('Match', () => {
    const MATCH = {
      score: 82,
      matched_skills: ['TypeScript'],
      missing_skills: ['GraphQL'],
      explanation: {
        summary: 'A strong fit for the role.',
        strengths: ['Years of React experience'],
        gaps: ['No GraphQL yet'],
      },
    }

    it('hides the ring and the insight card when there is no score', async () => {
      setup({ job: detail({ match: null }) })
      renderPage()

      await screen.findByRole('heading', { name: 'Software Engineer III' })
      expect(screen.queryByRole('img', { name: /match/i })).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Explain this match' })).not.toBeInTheDocument()
    })

    it('shows the ring, and explains the match on click', async () => {
      const user = userEvent.setup()
      setup({ job: detail({ match: 82 }), match: MATCH })
      renderPage()

      expect(await screen.findByRole('img', { name: '82% match' })).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Explain this match' }))

      expect(await screen.findByText('A strong fit for the role.')).toBeInTheDocument()
      expect(screen.getByText('Years of React experience')).toBeInTheDocument()
      expect(screen.getByText('No GraphQL yet')).toBeInTheDocument()
      expect(screen.getByText('TypeScript')).toBeInTheDocument()
      expect(screen.getByText('GraphQL')).toBeInTheDocument()
    })

    it('keeps the score and gives a friendly message when the AI has none', async () => {
      const user = userEvent.setup()
      setup({ job: detail({ match: 60 }), match: { ...MATCH, score: 60, explanation: null } })
      renderPage()

      await screen.findByText('60%')
      await user.click(screen.getByRole('button', { name: 'Explain this match' }))

      expect(
        await screen.findByText('AI is unavailable right now. The score above is still real.'),
      ).toBeInTheDocument()
    })

    it('keeps the score and gives a friendly message when over the AI limit', async () => {
      const user = userEvent.setup()
      setup({ job: detail({ match: 60 }), matchStatus: 429 })
      renderPage()

      await screen.findByText('60%')
      await user.click(screen.getByRole('button', { name: 'Explain this match' }))

      expect(
        await screen.findByText("You've reached the AI limit for now. Try again in a while."),
      ).toBeInTheDocument()
    })
  })
})
