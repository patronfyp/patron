import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import { failure, fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import AtsReport from './AtsReport'

const REPORT = {
  score: 78,
  pages: 1,
  words: 140,
  checks: [
    { label: 'Summary section', points: 10, max_points: 10, tip: null },
    { label: 'Bullet points', points: 8, max_points: 15, tip: 'Write your work as short bullets.' },
  ],
}

function renderReport(props = {}) {
  const queryClient = new QueryClient()
  const view = (next) => (
    <QueryClientProvider client={queryClient}>
      <AtsReport cvId="cv-1" version={1} template="classic" {...next} />
    </QueryClientProvider>
  )
  const result = render(view(props))
  return { rerender: (next) => result.rerender(view(next)) }
}

afterEach(restoreNetwork)

describe('AtsReport', () => {
  it('shows the score, each rule and how to get the missing points', async () => {
    const requests = fakeNetwork((config) => ok(config, REPORT))
    renderReport()

    expect(await screen.findByText('78')).toBeInTheDocument()
    expect(screen.getByText('Could be better')).toBeInTheDocument()
    expect(screen.getByText('1 page · 140 words')).toBeInTheDocument()
    expect(screen.getByText('10/10')).toBeInTheDocument()
    expect(screen.getByText('8/15')).toBeInTheDocument()
    expect(screen.getByText('Write your work as short bullets.')).toBeInTheDocument()
    expect(requests.map((request) => request.url)).toEqual(['/api/v1/cvs/cv-1/ats'])
  })

  it('checks again after a save, and after a change of template', async () => {
    const requests = fakeNetwork((config, call) => ok(config, { ...REPORT, score: 60 + call * 10 }))
    const view = renderReport()
    expect(await screen.findByText('70')).toBeInTheDocument()

    view.rerender({ version: 2 })
    expect(await screen.findByText('80')).toBeInTheDocument()
    expect(screen.getByText('Reads well')).toBeInTheDocument()

    view.rerender({ version: 2, template: 'modern' })
    expect(await screen.findByText('90')).toBeInTheDocument()
    expect(requests).toHaveLength(3)
  })

  it('does not ask again when nothing about the PDF changed', async () => {
    const requests = fakeNetwork((config) => ok(config, REPORT))
    const view = renderReport()
    await screen.findByText('78')

    view.rerender({ version: 1 })

    expect(requests).toHaveLength(1)
  })

  it('says why when it cannot be checked, and can try again', async () => {
    let broken = true
    fakeNetwork((config) => {
      if (broken) throw failure(config, 429, 'Too many checks. Try again in 5 minutes.')
      return ok(config, REPORT)
    })
    renderReport()

    expect(await screen.findByText('Too many checks. Try again in 5 minutes.')).toBeInTheDocument()

    broken = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('78')).toBeInTheDocument()
  })
})
