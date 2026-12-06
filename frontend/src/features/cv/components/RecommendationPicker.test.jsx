import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import RecommendationPicker from './RecommendationPicker'

const received = (id, name, text = `${name} says Ali is good.`) => ({
  id,
  endorser: {
    user_id: `u-${id}`,
    full_name: name,
    photo_url: null,
    avatar_url: null,
    headline: null,
    job_title: null,
    employer_name: null,
    university: null,
  },
  recommendation: text,
  job: { title: 'Backend Engineer', company: { name: 'Garner' } },
  responded_at: '2026-12-01T10:00:00Z',
})

function setup(items, { fail = false } = {}) {
  const asked = []
  fakeNetwork((config) => {
    if (config.url === '/api/v1/recommendations') {
      asked.push(config.params)
      if (fail) {
        const error = new Error('down')
        error.response = { status: 500, data: {}, config }
        throw error
      }
      return ok(config, { items, total: items.length })
    }
    return ok(config, {})
  })
  return asked
}

function renderPicker(value = [], onChange = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <RecommendationPicker value={value} onChange={onChange} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return onChange
}

afterEach(() => restoreNetwork())

describe('RecommendationPicker', () => {
  it('lists the recommendations I received that are submitted', async () => {
    const asked = setup([received('r-1', 'Sara'), received('r-2', 'Bilal')])
    renderPicker()

    expect(await screen.findByText('Sara')).toBeInTheDocument()
    expect(screen.getByText('Bilal')).toBeInTheDocument()
    expect(screen.getByText('Sara says Ali is good.')).toBeInTheDocument()
    expect(screen.getAllByText('For Backend Engineer, Garner')).toHaveLength(2)
    expect(asked).toEqual([{ as: 'candidate', status: 'submitted', limit: 50 }])
  })

  it('adds one to the chosen ones', async () => {
    setup([received('r-1', 'Sara'), received('r-2', 'Bilal')])
    const onChange = renderPicker(['r-1'])

    await userEvent.click(
      await screen.findByRole('button', { name: 'Add the recommendation from Bilal' }),
    )

    expect(onChange).toHaveBeenCalledWith(['r-1', 'r-2'])
  })

  it('removes one from the chosen ones', async () => {
    setup([received('r-1', 'Sara'), received('r-2', 'Bilal')])
    const onChange = renderPicker(['r-1', 'r-2'])

    await userEvent.click(
      await screen.findByRole('button', { name: 'Remove the recommendation from Sara' }),
    )

    expect(onChange).toHaveBeenCalledWith(['r-2'])
  })

  it('shows what is chosen apart from the rest, with a count', async () => {
    setup([received('r-1', 'Sara'), received('r-2', 'Bilal')])
    renderPicker(['r-2'])

    expect(await screen.findByText('On this CV: 1/5')).toBeInTheDocument()
    const chosen = screen.getByRole('list', { name: 'On this CV' })
    expect(chosen).toHaveTextContent('Bilal')
    expect(chosen).not.toHaveTextContent('Sara')
    expect(screen.getByRole('list', { name: 'Other recommendations' })).toHaveTextContent('Sara')
  })

  it('stops adding at five', async () => {
    const items = ['a', 'b', 'c', 'd', 'e', 'f'].map((id) => received(id, `Person ${id}`))
    setup(items)
    renderPicker(['a', 'b', 'c', 'd', 'e'])

    const add = await screen.findByRole('button', {
      name: 'Add the recommendation from Person f',
    })

    expect(add).toBeDisabled()
    expect(screen.getByText(/A CV shows up to 5/)).toBeInTheDocument()
  })

  it('drops a chosen id that is no longer on the list when the choice changes', async () => {
    // r-gone was withdrawn: it is not in the list any more.
    setup([received('r-1', 'Sara'), received('r-2', 'Bilal')])
    const onChange = renderPicker(['r-gone', 'r-1'])

    expect(await screen.findByText('On this CV: 1/5')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Add the recommendation from Bilal' }))

    expect(onChange).toHaveBeenCalledWith(['r-1', 'r-2'])
  })

  it('says what to do when there are none', async () => {
    setup([])
    renderPicker()

    expect(await screen.findByText(/No recommendations yet/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ask a connection' })).toHaveAttribute(
      'href',
      '/recommendations',
    )
  })

  it('says so when they can not be loaded, and tries again', async () => {
    const asked = setup([], { fail: true })
    renderPicker()

    await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(screen.getByText(/Couldn’t load your recommendations/)).toBeInTheDocument()
    expect(asked.length).toBeGreaterThan(1)
  })
})
