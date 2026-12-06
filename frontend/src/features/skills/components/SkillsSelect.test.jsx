import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Form } from 'antd'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import SkillsSelect from './SkillsSelect'

function setup(suggestions = ['Python', 'PostgreSQL']) {
  const asked = []
  fakeNetwork((config) => {
    if (config.url === '/api/v1/skills') {
      asked.push(config.params.q)
      if (suggestions instanceof Error) throw suggestions
      return ok(config, { items: suggestions })
    }
    return ok(config, {})
  })
  return asked
}

function renderSelect(initial = [], onChange = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <Form initialValues={{ skills: initial }} onValuesChange={(_c, all) => onChange(all.skills)}>
        <Form.Item name="skills">
          <SkillsSelect aria-label="Skills" />
        </Form.Item>
      </Form>
    </QueryClientProvider>,
  )
  return onChange
}

afterEach(() => restoreNetwork())

describe('SkillsSelect', () => {
  it('suggests skills once two letters are typed, and adds the one picked', async () => {
    const asked = setup()
    const onChange = renderSelect()

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'py')

    await userEvent.click(await screen.findByTitle('Python'))
    expect(asked).toEqual(['py'])
    expect(onChange).toHaveBeenLastCalledWith(['Python'])
  })

  it('asks nothing for one letter', async () => {
    const asked = setup()
    renderSelect()

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'p')
    await new Promise((resolve) => setTimeout(resolve, 500))

    expect(asked).toEqual([])
  })

  it('waits for a pause in typing before asking', async () => {
    const asked = setup()
    renderSelect()

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'pyth')
    await waitFor(() => expect(asked.length).toBeGreaterThan(0))

    // One request for what was typed, not one for every letter.
    expect(asked).toEqual(['pyth'])
  })

  it('leaves out skills already chosen, whatever their case', async () => {
    setup(['Python', 'PostgreSQL'])
    renderSelect(['python'])

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'p')
    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'o')

    await screen.findByTitle('PostgreSQL')
    expect(screen.queryByTitle('Python')).not.toBeInTheDocument()
  })

  it('still takes anything typed, with or without suggestions', async () => {
    setup([])
    const onChange = renderSelect()

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'Zig{Enter}')

    expect(onChange).toHaveBeenLastCalledWith(['Zig'])
  })

  it('works as a plain tag box when the suggestions fail to load', async () => {
    const failure = new Error('down')
    failure.response = { status: 500, data: {} }
    setup(failure)
    const onChange = renderSelect()

    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'Rust{Enter}')

    expect(onChange).toHaveBeenLastCalledWith(['Rust'])
  })
})
