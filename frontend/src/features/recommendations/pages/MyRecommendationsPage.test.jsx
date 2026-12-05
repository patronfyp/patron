import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import MyRecommendationsPage from './MyRecommendationsPage'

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

const job = {
  id: 'j-1',
  title: 'Software Engineer III',
  status: 'open',
  company: { name: 'Garner' },
}

const recommendation = (id, overrides = {}) => ({
  id,
  initiated_by: 'candidate',
  status: 'requested',
  my_side: 'endorser',
  job,
  candidate: person('u-cand', 'Sarah Chen'),
  endorser: person('u-end', 'Bob Khan'),
  request_note: null,
  recommendation: null,
  decline_reason: null,
  withdrawn_by_me: false,
  expires_at: null,
  responded_at: null,
  created_at: '2026-11-20T00:00:00Z',
  ...overrides,
})

function setup({ received = [], sent = [] } = {}) {
  fakeNetwork((config) => {
    if (config.url === '/api/v1/recommendations' && config.method === 'get') {
      const all = config.params.as === 'endorser' ? received : sent
      const offset = config.params.offset ?? 0
      const limit = config.params.limit ?? all.length
      return ok(config, { items: all.slice(offset, offset + limit), total: all.length })
    }
    return ok(config, {})
  })
}

function renderPage(path = '/recommendations') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/recommendations" element={<MyRecommendationsPage />} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('MyRecommendationsPage', () => {
  afterEach(() => restoreNetwork())

  it('shows the ones I am asked to write by default', async () => {
    setup({ received: [recommendation('r-1')] })
    renderPage()

    expect(await screen.findByText('Sarah Chen')).toBeInTheDocument()
    expect(screen.getByText('For Software Engineer III at Garner')).toBeInTheDocument()
    expect(screen.getByText('Waiting for a reply')).toBeInTheDocument()
  })

  it('switches to About me and shows the endorser instead', async () => {
    const user = userEvent.setup()
    setup({
      sent: [recommendation('r-2', { my_side: 'candidate', status: 'submitted' })],
    })
    renderPage()

    await user.click(screen.getByText('About me'))

    expect(await screen.findByText('Bob Khan')).toBeInTheDocument()
    expect(screen.getByText('Submitted')).toBeInTheDocument()
  })

  it('shows an empty state when there is nothing', async () => {
    setup()
    renderPage()

    expect(await screen.findByText(/Nothing here yet/)).toBeInTheDocument()
  })

  it('opens About me straight away from a link', async () => {
    setup({ sent: [recommendation('r-2', { my_side: 'candidate' })] })
    renderPage('/recommendations?tab=sent')

    expect(await screen.findByText('Bob Khan')).toBeInTheDocument()
  })

  it('shows an offer awaiting consent, in either tab', async () => {
    setup({
      received: [
        recommendation('r-3', {
          initiated_by: 'endorser',
          status: 'awaiting_consent',
        }),
      ],
    })
    renderPage()

    expect(await screen.findByText('Awaiting consent')).toBeInTheDocument()
  })

  it('loads the next page past the first 20', async () => {
    const user = userEvent.setup()
    const all = Array.from({ length: 21 }, (_, index) =>
      recommendation(`r-${index}`, { candidate: person(`u-${index}`, `Person ${index}`) }),
    )
    setup({ received: all })
    renderPage()

    expect(await screen.findByText('Person 0')).toBeInTheDocument()
    expect(screen.queryByText('Person 20')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Load more' }))

    expect(await screen.findByText('Person 20')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Load more' })).not.toBeInTheDocument()
  })
})
