import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import ConnectionPicker from './ConnectionPicker'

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

function setup(people) {
  fakeNetwork((config) => {
    if (config.url === '/api/v1/connections') {
      const items = people.map((p) => ({ person: p, connection_type: 'connection' }))
      return ok(config, { items, total: items.length })
    }
    return ok(config, {})
  })
}

function renderPicker(onPick = vi.fn(), jobId = undefined) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <ConnectionPicker onPick={onPick} jobId={jobId} />
    </QueryClientProvider>,
  )
  return onPick
}

describe('ConnectionPicker', () => {
  afterEach(() => restoreNetwork())

  describe('for a job', () => {
    const suggestion = (id, name, extra = {}) => ({
      person: person(id, name),
      score: 0,
      best_fit: false,
      reasons: [],
      ...extra,
    })

    const EXPLAIN = '/api/v1/recommendations/suggestions/explain'

    function setupSuggestions(items, { aiAvailable = false, explain } = {}) {
      const calls = []
      fakeNetwork((config) => {
        calls.push({ url: config.url, params: config.params })
        if (config.url === '/api/v1/recommendations/suggestions') {
          return ok(config, { items, total: items.length })
        }
        if (config.url === '/api/v1/ai/status') return ok(config, { available: aiAvailable })
        if (config.url === EXPLAIN) {
          if (!explain) {
            const error = new Error('down')
            error.response = { status: 503, data: {} }
            throw error
          }
          return ok(config, { items: explain })
        }
        return ok(config, {})
      })
      return calls
    }

    const FIT = suggestion('u-1', 'Sarah Chen', {
      score: 80,
      best_fit: true,
      reasons: ['Verified at the same employer as you'],
    })

    it('asks for the ranking of this job and shows the tag and the reasons', async () => {
      const calls = setupSuggestions([
        suggestion('u-1', 'Sarah Chen', {
          score: 80,
          best_fit: true,
          reasons: [
            'Lists 2 of the job’s skills: Python, FastAPI',
            'Verified at the same employer as you',
          ],
        }),
        suggestion('u-2', 'Bob Khan'),
      ])
      renderPicker(vi.fn(), 'job-1')

      const options = await screen.findAllByRole('option')

      expect(options[0]).toHaveTextContent('Sarah Chen')
      expect(options[0]).toHaveTextContent('Best fit')
      expect(options[0]).toHaveTextContent('Lists 2 of the job’s skills: Python, FastAPI')
      expect(options[0]).toHaveTextContent('Verified at the same employer as you')
      expect(options[1]).not.toHaveTextContent('Best fit')
      const asked = calls.find((call) => call.url === '/api/v1/recommendations/suggestions')
      expect(asked.params.job_id).toBe('job-1')
      expect(calls.some((call) => call.url === '/api/v1/connections')).toBe(false)
    })

    it('swaps in the AI sentence for the best fit, when AI is available', async () => {
      setupSuggestions([FIT, suggestion('u-2', 'Bob Khan')], {
        aiAvailable: true,
        explain: [{ user_id: 'u-1', reason: 'They work in your field and share your employer.' }],
      })
      renderPicker(vi.fn(), 'job-1')

      expect(
        await screen.findByText('They work in your field and share your employer.'),
      ).toBeInTheDocument()
      expect(screen.queryByText('Verified at the same employer as you')).not.toBeInTheDocument()
    })

    it('keeps the plain reasons when the AI fails', async () => {
      const calls = setupSuggestions([FIT], { aiAvailable: true })
      renderPicker(vi.fn(), 'job-1')

      expect(await screen.findByText('Verified at the same employer as you')).toBeInTheDocument()
      await vi.waitFor(() => expect(calls.some((call) => call.url === EXPLAIN)).toBe(true))
      expect(screen.getByText('Verified at the same employer as you')).toBeInTheDocument()
    })

    it('does not ask the AI when it is unavailable or nobody is tagged', async () => {
      const calls = setupSuggestions([FIT], { aiAvailable: false })
      renderPicker(vi.fn(), 'job-1')
      await screen.findByText('Verified at the same employer as you')

      expect(calls.some((call) => call.url === EXPLAIN)).toBe(false)
    })

    it('still picks a person with a click', async () => {
      setupSuggestions([suggestion('u-1', 'Sarah Chen', { best_fit: true })])
      const onPick = renderPicker(vi.fn(), 'job-1')

      await userEvent.click(await screen.findByRole('button', { name: /Sarah Chen/ }))

      expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ user_id: 'u-1' }))
    })
  })

  it('marks options for assistive tech and moves the highlight with the arrow keys', async () => {
    const user = userEvent.setup()
    setup([person('u-1', 'Sarah Chen'), person('u-2', 'Bob Khan')])
    const onPick = renderPicker()

    const options = await screen.findAllByRole('option')
    expect(options).toHaveLength(2)
    expect(options[0]).toHaveAttribute('aria-selected', 'true')
    expect(options[1]).toHaveAttribute('aria-selected', 'false')

    await user.click(screen.getByRole('textbox'))
    await user.keyboard('{ArrowDown}')
    expect(options[1]).toHaveAttribute('aria-selected', 'true')

    await user.keyboard('{Enter}')
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ user_id: 'u-2' }))
  })

  it('still takes typing while the first request is pending', async () => {
    // The request never answers: the list has no data yet, and typing re-renders it.
    fakeNetwork(() => new Promise(() => {}))
    renderPicker()

    await userEvent.type(screen.getByRole('textbox'), 'abc')

    expect(screen.getByRole('textbox')).toHaveValue('abc')
  })

  it('still takes typing after the request failed', async () => {
    fakeNetwork((config) => {
      const error = new Error('down')
      error.response = { status: 500, data: {}, config }
      throw error
    })
    renderPicker()
    await screen.findByText(/Couldn’t load/)

    await userEvent.type(screen.getByRole('textbox'), 'abc')

    expect(screen.getByRole('textbox')).toHaveValue('abc')
  })
})
