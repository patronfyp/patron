import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { savedCv } from '../test/cvData'

import CvListPage from './CvListPage'

const summary = (extra) => {
  const {
    id,
    name,
    template,
    is_default: isDefault,
    version,
    updated_at: updatedAt,
  } = savedCv(extra)
  return { id, name, template, is_default: isDefault, version, updated_at: updatedAt }
}

function setup(items) {
  const writes = []
  fakeNetwork((config) => {
    if (config.method === 'get' && config.url === '/api/v1/cvs') return ok(config, { items })
    const body = config.data ? JSON.parse(config.data) : {}
    writes.push({ method: config.method, url: config.url, body })
    return ok(config, savedCv({ id: 'cv-new', name: body.name, template: body.template }))
  })
  return writes
}

function renderList() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/cvs']}>
          <Routes>
            <Route path="/cvs" element={<CvListPage />} />
            <Route path="/cvs/:cvId" element={<p>Editor open</p>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

afterEach(() => restoreNetwork())

describe('CvListPage', () => {
  it('lists my CVs, marks the default, and links each to its editor', async () => {
    setup([
      summary(),
      summary({ id: 'cv-2', name: 'Data CV', is_default: false, template: 'modern' }),
    ])
    renderList()

    const backend = await screen.findByRole('link', { name: /Backend CV/ })
    expect(backend).toHaveAttribute('href', '/cvs/cv-1')
    expect(within(backend).getByText('Default')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Data CV/ })).toHaveTextContent('Modern')
  })

  it('says what to do when there are none', async () => {
    setup([])
    renderList()

    expect(await screen.findByText(/No CVs yet/)).toBeInTheDocument()
  })

  it('creates a CV from a template and opens it', async () => {
    const writes = setup([])
    renderList()

    await userEvent.click(await screen.findByRole('button', { name: 'New CV' }))
    const dialog = await screen.findByRole('dialog', { name: 'New CV' })
    await userEvent.type(within(dialog).getByLabelText('Name'), '  Backend roles ')
    await userEvent.click(within(dialog).getByText('Compact'))
    await userEvent.click(within(dialog).getByText('A blank page'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Create CV' }))

    expect(await screen.findByText('Editor open')).toBeInTheDocument()
    expect(writes).toEqual([
      {
        method: 'post',
        url: '/api/v1/cvs',
        body: { name: 'Backend roles', template: 'compact', prefill: false },
      },
    ])
  })

  it('starts from the profile and the classic template unless told otherwise', async () => {
    const writes = setup([])
    renderList()

    await userEvent.click(await screen.findByRole('button', { name: 'New CV' }))
    const dialog = await screen.findByRole('dialog', { name: 'New CV' })
    await userEvent.type(within(dialog).getByLabelText('Name'), 'Main')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Create CV' }))

    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0].body).toEqual({ name: 'Main', template: 'classic', prefill: true })
  })

  it('needs a name', async () => {
    const writes = setup([])
    renderList()

    await userEvent.click(await screen.findByRole('button', { name: 'New CV' }))
    const dialog = await screen.findByRole('dialog', { name: 'New CV' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Create CV' }))

    expect(await within(dialog).findByText('Give this CV a name')).toBeInTheDocument()
    expect(writes).toEqual([])
  })

  it('stops at five CVs', async () => {
    setup([1, 2, 3, 4, 5].map((n) => summary({ id: `cv-${n}`, name: `CV ${n}` })))
    renderList()

    expect(await screen.findByText(/the most you can keep/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'New CV' })).toBeDisabled()
  })
})
