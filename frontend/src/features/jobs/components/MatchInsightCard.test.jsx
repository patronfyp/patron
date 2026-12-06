import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import MatchInsightCard from './MatchInsightCard'

const MATCH = (summary) => ({
  score: 82,
  matched_skills: ['React'],
  missing_skills: [],
  explanation: { summary, strengths: [], gaps: [] },
})

function setup() {
  fakeNetwork((config) => {
    if (config.url === '/api/v1/jobs/j-1/match') return ok(config, MATCH('Great fit for Job 1.'))
    if (config.url === '/api/v1/jobs/j-2/match') return ok(config, MATCH('Great fit for Job 2.'))
    return ok(config, {})
  })
}

describe('MatchInsightCard', () => {
  afterEach(() => restoreNetwork())

  it('resets to the button instead of keeping a stale answer when the job changes', async () => {
    const user = userEvent.setup()
    setup()
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const { rerender } = render(
      <QueryClientProvider client={queryClient}>
        <MatchInsightCard key="j-1" jobId="j-1" />
      </QueryClientProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'Explain this match' }))
    expect(await screen.findByText('Great fit for Job 1.')).toBeInTheDocument()

    // A new job, as JobDetailPage passes `key={job.id}` for exactly this.
    rerender(
      <QueryClientProvider client={queryClient}>
        <MatchInsightCard key="j-2" jobId="j-2" />
      </QueryClientProvider>,
    )

    expect(screen.queryByText('Great fit for Job 1.')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Explain this match' })).toBeInTheDocument()
  })
})
