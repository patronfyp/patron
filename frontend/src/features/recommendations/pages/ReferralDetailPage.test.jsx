import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import ReferralDetailPage from './ReferralDetailPage'

const person = (id, name) => ({
  user_id: id,
  full_name: name,
  photo_url: null,
  avatar_url: null,
  headline: null,
  job_title: 'Engineer',
  employer_name: null,
  university: null,
})

const referral = (extra = {}) => ({
  id: 'ref-1',
  initiated_by: 'endorser',
  status: 'awaiting_consent',
  my_side: 'candidate',
  job: { id: 'j-1', title: 'Backend Engineer', status: 'open', company: { name: 'Garner' } },
  candidate: person('u-ali', 'Ali Khan'),
  endorser: person('u-sara', 'Sara Ahmed'),
  request_note: null,
  recommendation: 'Ali owned our payments API and every incident on it with real care.',
  decline_reason: null,
  withdrawn_by_me: false,
  expires_at: '2027-01-01T00:00:00Z',
  responded_at: null,
  created_at: '2026-12-07T10:00:00Z',
  reference_code: 'REF-7K3QF2',
  bonus_eligible: null,
  ...extra,
})

function setup(item) {
  const posts = []
  fakeNetwork((config) => {
    if (config.method === 'get' && config.url === '/api/v1/referrals/ref-1') {
      if (!item) {
        const error = new Error('Not found')
        error.response = { status: 404, data: {}, config }
        throw error
      }
      return ok(config, item)
    }
    if (config.method === 'post') {
      posts.push(config.url)
      return ok(config, { ...item, status: 'submitted', bonus_eligible: true })
    }
    return ok(config, {})
  })
  return posts
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/referrals/ref-1']}>
          <Routes>
            <Route path="/referrals/:recommendationId" element={<ReferralDetailPage />} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

afterEach(() => restoreNetwork())

describe('ReferralDetailPage', () => {
  it('asks the candidate to consent, then shows the bonus eligibility', async () => {
    const posts = setup(referral())
    renderPage()

    expect(await screen.findByText('REF-7K3QF2')).toBeInTheDocument()
    expect(screen.getByText(/Sara Ahmed referred you for this job/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Agree to be put forward' }))

    await waitFor(() => expect(posts).toEqual(['/api/v1/referrals/ref-1/accept']))
    expect(await screen.findByText(/Eligible for the referral bonus/)).toBeInTheDocument()
  })

  it('gives the referrer the form for a request', async () => {
    setup(
      referral({
        initiated_by: 'candidate',
        status: 'requested',
        my_side: 'endorser',
        recommendation: null,
        reference_code: null,
      }),
    )
    renderPage()

    expect(await screen.findByText('Write your referral')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Submit referral' })).toBeDisabled()
    expect(screen.queryByText('Reference code')).not.toBeInTheDocument()
  })

  it('shows the company’s answer, and no longer offers to withdraw', async () => {
    setup(referral({ status: 'submitted', company_status: 'shortlisted' }))
    renderPage()

    expect(await screen.findByText('Garner shortlisted this.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Withdraw' })).not.toBeInTheDocument()
  })

  it('explains a referral that is not mine', async () => {
    setup(null)
    renderPage()

    expect(
      await screen.findByText('That referral doesn’t exist, or isn’t one of yours.'),
    ).toBeInTheDocument()
  })
})
