import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import RecommendationDetailPage from './RecommendationDetailPage'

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

const recommendation = (overrides = {}) => ({
  id: 'r-1',
  initiated_by: 'candidate',
  status: 'requested',
  my_side: 'endorser',
  job,
  candidate: person('u-cand', 'Sarah Chen'),
  endorser: person('u-end', 'Bob Khan'),
  request_note: 'Would really appreciate your help!',
  recommendation: null,
  decline_reason: null,
  withdrawn_by_me: false,
  expires_at: '2026-12-01T00:00:00Z',
  responded_at: null,
  created_at: '2026-11-20T00:00:00Z',
  ...overrides,
})

function setup({
  record = recommendation(),
  status = 200,
  aiAvailable = true,
  aiDraft = null,
} = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, data: config.data })
    if (config.url === '/api/v1/recommendations/r-1' && config.method === 'get') {
      if (status !== 200) {
        const error = new Error('Not found')
        error.response = { status, data: { detail: 'No such recommendation' } }
        throw error
      }
      return ok(config, record)
    }
    if (config.method === 'get' && config.url === '/api/v1/ai/status') {
      return ok(config, { available: aiAvailable })
    }
    if (config.method === 'post' && config.url === '/api/v1/recommendations/r-1/ai/draft') {
      if (!aiDraft) {
        const error = new Error('unavailable')
        error.response = { status: 503, data: { detail: 'AI is unavailable right now.' } }
        throw error
      }
      return ok(config, aiDraft)
    }
    if (config.url === '/api/v1/recommendations/r-1/submit' && config.method === 'post') {
      return ok(config, {
        ...record,
        status: 'submitted',
        recommendation: JSON.parse(config.data).recommendation,
      })
    }
    if (config.url === '/api/v1/recommendations/r-1/decline' && config.method === 'post') {
      return ok(config, { ...record, status: 'declined' })
    }
    if (config.url === '/api/v1/recommendations/r-1/accept' && config.method === 'post') {
      return ok(config, { ...record, status: 'submitted' })
    }
    if (config.url === '/api/v1/recommendations/r-1/withdraw' && config.method === 'post') {
      return ok(config, { ...record, status: 'withdrawn', withdrawn_by_me: true })
    }
    return ok(config, {})
  })
  return calls
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/recommendations/r-1']}>
          <Routes>
            <Route
              path="/recommendations/:recommendationId"
              element={<RecommendationDetailPage />}
            />
            <Route path="/recommendations" element={<p>My recommendations</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('RecommendationDetailPage', () => {
  afterEach(() => restoreNetwork())

  it('shows the endorser a review form with the note, while it is pending', async () => {
    setup()
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Sarah Chen' })).toBeInTheDocument()
    expect(screen.getByText('For Software Engineer III at Garner')).toBeInTheDocument()
    expect(screen.getByText('Would really appreciate your help!')).toBeInTheDocument()
    expect(screen.getByText('Waiting for a reply')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download their CV/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Submit recommendation' })).toBeDisabled()
  })

  it('blocks submitting under the minimum length', async () => {
    const user = userEvent.setup()
    setup()
    renderPage()

    await user.type(await screen.findByPlaceholderText(/good fit for this role/), 'Too short.')

    expect(screen.getByText(/Write at least 50 characters/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Submit recommendation' })).toBeDisabled()
  })

  it('submits the recommendation once it is long enough', async () => {
    const user = userEvent.setup()
    const calls = setup()
    renderPage()

    const text =
      'Bob is an outstanding engineer who consistently ships high quality, well tested code on time.'
    await user.type(await screen.findByPlaceholderText(/good fit for this role/), text)
    await user.click(screen.getByRole('button', { name: 'Submit recommendation' }))

    await waitFor(() =>
      expect(
        calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/r-1/submit'),
      ).toBe(true),
    )
    expect(await screen.findByText(text)).toBeInTheDocument()
    expect(screen.getByText('Submitted')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Submit recommendation' })).not.toBeInTheDocument()
  })

  it('declines with a private reason that never reaches the candidate', async () => {
    const user = userEvent.setup()
    const calls = setup()
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Decline' }))
    await user.type(screen.getByLabelText(/Reason/), 'Do not know them well enough')
    await user.click(screen.getByRole('button', { name: 'Confirm decline' }))

    await waitFor(() =>
      expect(
        calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/r-1/decline'),
      ).toBe(true),
    )
    const sent = calls.find((c) => c.url === '/api/v1/recommendations/r-1/decline')
    expect(JSON.parse(sent.data)).toEqual({ reason: 'Do not know them well enough' })
    expect(await screen.findByText('Declined')).toBeInTheDocument()
  })

  it('shows the candidate a waiting message and lets them withdraw', async () => {
    const user = userEvent.setup()
    const calls = setup({ record: recommendation({ my_side: 'candidate' }) })
    renderPage()

    expect(await screen.findByText('Waiting for Bob Khan to reply.')).toBeInTheDocument()
    expect(screen.queryByText('Submit recommendation')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Withdraw' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Withdraw' }))

    await waitFor(() =>
      expect(
        calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/r-1/withdraw'),
      ).toBe(true),
    )
    expect(await screen.findByText('Withdrawn')).toBeInTheDocument()
  })

  it('shows the candidate a declined status with no reason - the backend never sends one not theirs', async () => {
    // The endorser's own reason for declining an ask never reaches the
    // candidate's payload at all (filtered server-side), not just hidden here.
    setup({
      record: recommendation({ my_side: 'candidate', status: 'declined', decline_reason: null }),
    })
    renderPage()

    await screen.findByRole('heading', { name: 'Bob Khan' })
    expect(screen.queryByText('Your reason (private)')).not.toBeInTheDocument()
  })

  it('shows a decline reason to whoever declined, whichever side they are', async () => {
    setup({
      record: recommendation({
        my_side: 'candidate',
        status: 'declined',
        decline_reason: 'Changed my mind',
      }),
    })
    renderPage()

    expect(await screen.findByText('Changed my mind')).toBeInTheDocument()
  })

  describe('Consent (5B)', () => {
    const offer = (overrides = {}) =>
      recommendation({
        my_side: 'candidate',
        initiated_by: 'endorser',
        status: 'awaiting_consent',
        request_note: null,
        recommendation: 'Sarah would be a great fit for this role.',
        ...overrides,
      })

    it('shows the candidate the recommendation and lets them agree', async () => {
      const calls = setup({ record: offer() })
      renderPage()

      expect(
        await screen.findByText('Sarah would be a great fit for this role.'),
      ).toBeInTheDocument()
      expect(screen.getByText(/Bob Khan recommended you for this job/)).toBeInTheDocument()

      await userEvent.click(screen.getByRole('button', { name: 'Agree to be put forward' }))

      await waitFor(() =>
        expect(
          calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/r-1/accept'),
        ).toBe(true),
      )
      expect(await screen.findByText('Submitted')).toBeInTheDocument()
    })

    it('lets the candidate decline with a private reason', async () => {
      const user = userEvent.setup()
      const calls = setup({ record: offer() })
      renderPage()

      await user.click(await screen.findByRole('button', { name: 'Decline' }))
      await user.type(screen.getByLabelText(/Reason/), 'Not interested right now')
      await user.click(screen.getByRole('button', { name: 'Confirm decline' }))

      await waitFor(() =>
        expect(
          calls.some((c) => c.method === 'post' && c.url === '/api/v1/recommendations/r-1/decline'),
        ).toBe(true),
      )
      const sent = calls.find((c) => c.url === '/api/v1/recommendations/r-1/decline')
      expect(JSON.parse(sent.data)).toEqual({ reason: 'Not interested right now' })
    })

    it('shows the endorser a waiting message, not a review form', async () => {
      setup({ record: offer({ my_side: 'endorser' }) })
      renderPage()

      expect(await screen.findByText('Waiting for Sarah Chen to agree.')).toBeInTheDocument()
      expect(
        screen.queryByRole('button', { name: 'Agree to be put forward' }),
      ).not.toBeInTheDocument()
      expect(screen.queryByPlaceholderText(/good fit for this role/)).not.toBeInTheDocument()
    })

    it('lets either side withdraw while it awaits consent', async () => {
      setup({ record: offer() })
      renderPage()

      expect(await screen.findByRole('button', { name: 'Withdraw' })).toBeInTheDocument()
    })
  })

  describe('Draft with AI', () => {
    const DRAFT = { recommendation: 'Bob is a reliable engineer who ships on time.' }

    it('fills the text box from the AI draft', async () => {
      setup({ aiDraft: DRAFT })
      renderPage()

      await screen.findByRole('button', { name: 'Draft with AI' })
      await waitFor(() =>
        expect(screen.getByRole('button', { name: 'Draft with AI' })).toBeEnabled(),
      )
      await userEvent.click(screen.getByRole('button', { name: 'Draft with AI' }))

      expect(await screen.findByDisplayValue(DRAFT.recommendation)).toBeInTheDocument()
    })

    it('is disabled when AI is not configured', async () => {
      setup({ aiAvailable: false })
      renderPage()

      expect(await screen.findByRole('button', { name: 'Draft with AI' })).toBeDisabled()
    })

    it('shows the server error when AI fails', async () => {
      setup({ aiDraft: null })
      renderPage()

      await screen.findByRole('button', { name: 'Draft with AI' })
      await waitFor(() =>
        expect(screen.getByRole('button', { name: 'Draft with AI' })).toBeEnabled(),
      )
      await userEvent.click(screen.getByRole('button', { name: 'Draft with AI' }))

      expect(await screen.findByText('AI is unavailable right now.')).toBeInTheDocument()
    })

    it('hides the button while declining', async () => {
      const user = userEvent.setup()
      setup({ aiDraft: DRAFT })
      renderPage()

      await user.click(await screen.findByRole('button', { name: 'Decline' }))

      expect(screen.queryByRole('button', { name: 'Draft with AI' })).not.toBeInTheDocument()
    })

    it('asks before replacing text the endorser already typed', async () => {
      const user = userEvent.setup()
      setup({ aiDraft: DRAFT })
      renderPage()

      await screen.findByRole('button', { name: 'Draft with AI' })
      await waitFor(() =>
        expect(screen.getByRole('button', { name: 'Draft with AI' })).toBeEnabled(),
      )
      await user.type(screen.getByRole('textbox'), 'My own draft so far.')
      await user.click(screen.getByRole('button', { name: 'Draft with AI' }))

      expect((await screen.findAllByText('Replace what you’ve written?')).length).toBeGreaterThan(
        0,
      )
      expect(screen.getByDisplayValue('My own draft so far.')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Replace' }))

      expect(await screen.findByDisplayValue(DRAFT.recommendation)).toBeInTheDocument()
    })
  })

  it('offers a way back when the recommendation does not exist', async () => {
    const user = userEvent.setup()
    setup({ status: 404 })
    renderPage()

    expect(
      await screen.findByText('That recommendation doesn’t exist, or isn’t one of yours.'),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Back to your recommendations' }))
    expect(await screen.findByText('My recommendations')).toBeInTheDocument()
  })
})
