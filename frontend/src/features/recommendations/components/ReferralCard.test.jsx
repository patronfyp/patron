import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import ReferralCard from './ReferralCard'

const SARA = {
  user_id: 'u-sara',
  full_name: 'Sara Ahmed',
  photo_url: null,
  avatar_url: null,
  headline: null,
  job_title: 'Engineer',
  employer_name: 'Garner',
  university: null,
}
const JOB = { id: 'j-1', title: 'Backend Engineer', company: { name: 'Garner' } }
const NOBODY = { accepts_referrals: true, can_refer: false, referrers: [] }

const EXPLAIN = '/api/v1/referrals/options/explain'

function setup(options, { status = 200, aiAvailable = false, explain } = {}) {
  const log = { asked: 0, requests: [], explained: 0 }
  fakeNetwork((config) => {
    if (config.url === '/api/v1/ai/status') return ok(config, { available: aiAvailable })
    if (config.url === EXPLAIN) {
      log.explained += 1
      if (!explain) {
        const error = new Error('down')
        error.response = { status: 503, data: {}, config }
        throw error
      }
      return ok(config, { items: explain })
    }
    if (config.url === '/api/v1/referrals/options') {
      log.asked += 1
      if (status !== 200) {
        const error = new Error('down')
        error.response = { status, data: {}, config }
        throw error
      }
      return ok(config, options)
    }
    if (config.url === '/api/v1/cvs') return ok(config, { items: [] })
    if (config.method === 'post' && config.url === '/api/v1/referrals/requests') {
      log.requests.push(JSON.parse(config.data))
      return ok(config, { id: 'ref-1' })
    }
    return ok(config, {})
  })
  return log
}

function renderCard({ job = JOB, isCandidate = true } = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter>
          <ReferralCard job={job} isCandidate={isCandidate} />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

afterEach(() => restoreNetwork())

describe('ReferralCard', () => {
  it('asks a connection who works there for a referral', async () => {
    const log = setup({ ...NOBODY, referrers: [SARA] })
    renderCard()

    await userEvent.click(
      await screen.findByRole('button', { name: 'Ask Sara Ahmed for a referral' }),
    )
    await userEvent.click(await screen.findByRole('button', { name: 'Send request' }))

    expect(await screen.findByText('Request sent')).toBeInTheDocument()
    expect(log.requests).toEqual([{ job_id: 'j-1', endorser_id: 'u-sara', note: null }])
    expect(screen.queryByRole('button', { name: 'Refer someone' })).not.toBeInTheDocument()
  })

  describe('best fit', () => {
    const BILAL = { ...SARA, user_id: 'u-bilal', full_name: 'Bilal Khan' }
    const FIT = {
      ...SARA,
      best_fit: true,
      reasons: ['Lists 2 of the job’s skills: Python, FastAPI'],
    }

    it('tags the best fit and says why', async () => {
      const log = setup({ ...NOBODY, referrers: [FIT, BILAL] })
      renderCard()

      const sara = (await screen.findByText('Sara Ahmed')).closest('li')
      expect(sara).toHaveTextContent('Best fit')
      expect(sara).toHaveTextContent('Lists 2 of the job’s skills: Python, FastAPI')
      expect(screen.getByText('Bilal Khan').closest('li')).not.toHaveTextContent('Best fit')
      expect(log.explained).toBe(0)
    })

    it('swaps in the AI sentence when AI is available', async () => {
      setup(
        { ...NOBODY, referrers: [FIT, BILAL] },
        {
          aiAvailable: true,
          explain: [{ user_id: 'u-sara', reason: 'They work there and share your stack.' }],
        },
      )
      renderCard()

      expect(await screen.findByText('They work there and share your stack.')).toBeInTheDocument()
      expect(
        screen.queryByText('Lists 2 of the job’s skills: Python, FastAPI'),
      ).not.toBeInTheDocument()
    })

    it('keeps the plain reasons when the AI fails', async () => {
      const log = setup({ ...NOBODY, referrers: [FIT] }, { aiAvailable: true })
      renderCard()

      expect(
        await screen.findByText('Lists 2 of the job’s skills: Python, FastAPI'),
      ).toBeInTheDocument()
      await waitFor(() => expect(log.explained).toBe(1))
      expect(screen.getByText('Lists 2 of the job’s skills: Python, FastAPI')).toBeInTheDocument()
    })
  })

  it('says when nobody I know works there, and mentions the bonus', async () => {
    setup(NOBODY)
    renderCard({ job: { ...JOB, referral_bonus: true } })

    expect(
      await screen.findByText(/None of your connections has a verified Garner work email/),
    ).toBeInTheDocument()
    expect(screen.getByText('This job pays a referral bonus.')).toBeInTheDocument()
  })

  it('says when the company takes no referrals', async () => {
    setup({ accepts_referrals: false, can_refer: false, referrers: [] })
    renderCard()

    expect(await screen.findByText('Garner doesn’t take employee referrals.')).toBeInTheDocument()
  })

  it('lets an employee refer someone', async () => {
    setup({ ...NOBODY, can_refer: true })
    renderCard({ isCandidate: false })

    await userEvent.click(await screen.findByRole('button', { name: 'Refer someone' }))

    expect(await screen.findByRole('dialog')).toHaveTextContent('Refer someone')
  })

  it('shows nothing to someone who can neither be referred nor refer', async () => {
    const log = setup(NOBODY)
    const { container } = renderCard({ isCandidate: false })

    await waitFor(() => expect(log.asked).toBe(1))
    expect(container.querySelector('section')).toBeNull()
  })

  it('offers a retry when the check fails', async () => {
    const log = setup(NOBODY, { status: 500 })
    renderCard()

    await userEvent.click(await screen.findByRole('button', { name: 'Retry' }))

    await waitFor(() => expect(log.asked).toBe(2))
  })
})
