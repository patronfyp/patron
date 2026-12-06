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

function renderPicker(onPick = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <ConnectionPicker onPick={onPick} />
    </QueryClientProvider>,
  )
  return onPick
}

describe('ConnectionPicker', () => {
  afterEach(() => restoreNetwork())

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
