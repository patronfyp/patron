import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import SalaryGuide from './SalaryGuide'

const ANSWER = {
  market: { low: 120000, high: 180000, note: 'Skills move it up.' },
  ours: { count: 4, low: 100000, high: 260000, same_level: true },
}

function renderGuide(props = {}, answer = ANSWER) {
  const sent = []
  fakeNetwork((config) => {
    sent.push({ url: config.url, body: JSON.parse(config.data) })
    return ok(config, answer)
  })
  const onUse = vi.fn()
  const view = (next) => (
    <QueryClientProvider client={new QueryClient()}>
      <AntApp>
        <SalaryGuide
          title="Backend Engineer"
          location="Lahore"
          level="junior"
          onUse={onUse}
          {...props}
          {...next}
        />
      </AntApp>
    </QueryClientProvider>
  )
  const result = render(view())
  return { sent, onUse, rerender: (next) => result.rerender(view(next)) }
}

const ask = () => userEvent.click(screen.getByRole('button', { name: /Estimate market salary/ }))

afterEach(restoreNetwork)

describe('SalaryGuide', () => {
  it('asks only when pressed, with the job and its city', async () => {
    const { sent } = renderGuide({ skills: ['Python'] })
    expect(sent).toEqual([])

    await ask()

    expect(await screen.findByText('PKR 120,000 – 180,000 a month')).toBeVisible()
    expect(sent).toEqual([
      {
        url: '/api/v1/jobs/ai/salary',
        body: {
          title: 'Backend Engineer',
          location: 'Lahore',
          level: 'junior',
          skills: ['Python'],
        },
      },
    ])
  })

  it('says it is an estimate, shows our jobs beside it, and fills when asked', async () => {
    const { onUse } = renderGuide()
    await ask()

    expect(await screen.findByText(/AI estimate for Lahore, not live market data/)).toBeVisible()
    expect(screen.getByText(/4 open jobs like this on Patron pay PKR 100,000/)).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Use this range' }))
    expect(onUse).toHaveBeenCalledWith(ANSWER.market)
  })

  it('drops figures that were for another city', async () => {
    const { rerender } = renderGuide()
    await ask()
    await screen.findByText('PKR 120,000 – 180,000 a month')

    rerender({ location: 'Karachi' })

    expect(screen.queryByText('PKR 120,000 – 180,000 a month')).not.toBeInTheDocument()
  })

  it('says so when there is no estimate', async () => {
    renderGuide({}, { market: null, ours: { count: 0, low: null, high: null } })
    await ask()

    expect(await screen.findByText(/could not estimate/)).toBeVisible()
  })

  it('needs a title first', () => {
    renderGuide({ title: '  ' })

    expect(screen.getByRole('button', { name: /Estimate market salary/ })).toBeDisabled()
  })
})
