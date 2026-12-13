import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import AskRecommendationModal from './AskRecommendationModal'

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
const cv = (id, name, isDefault = false) => ({
  id,
  name,
  template: 'classic',
  is_default: isDefault,
  version: 1,
  updated_at: '2026-12-05T10:00:00Z',
})

function setup({ cvs = [], cvsFail = false } = {}) {
  const log = { cvListAsked: 0, requests: [], drafts: [] }
  fakeNetwork((config) => {
    if (config.method === 'get' && config.url === '/api/v1/recommendations/suggestions') {
      return ok(config, {
        items: [{ person: SARA, score: 0, best_fit: false, reasons: [] }],
        total: 1,
      })
    }
    if (config.method === 'get' && config.url === '/api/v1/cvs') {
      log.cvListAsked += 1
      if (cvsFail) {
        const error = new Error('down')
        error.response = { status: 500, data: {}, config }
        throw error
      }
      return ok(config, { items: cvs })
    }
    if (config.method === 'post' && config.url === '/api/v1/recommendations/requests') {
      log.requests.push(JSON.parse(config.data))
      return ok(config, { id: 'r-1' })
    }
    if (config.url === '/api/v1/ai/status') return ok(config, { available: true })
    if (config.url === '/api/v1/recommendations/requests/ai/note') {
      log.drafts.push(JSON.parse(config.data))
      return ok(config, { note: 'Could you recommend me for this role?' })
    }
    return ok(config, {})
  })
  return log
}

function renderModal() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter>
          <AskRecommendationModal
            open
            onClose={() => {}}
            job={{ id: 'j-1', title: 'Backend Engineer' }}
          />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

async function pickSara() {
  const row = await screen.findByRole('option', { name: /Sara Ahmed/ })
  await userEvent.click(within(row).getByRole('button'))
}

afterEach(() => restoreNetwork())

describe('AskRecommendationModal: the CV they can read', () => {
  it('asks for my CVs only once someone is picked', async () => {
    const log = setup({ cvs: [cv('cv-1', 'Backend CV', true)] })
    renderModal()

    await screen.findByRole('option', { name: /Sara Ahmed/ })
    expect(log.cvListAsked).toBe(0)

    await pickSara()
    await screen.findByText('The CV they can read')
    expect(log.cvListAsked).toBe(1)
  })

  it('offers my default CV first, and sends it with the request', async () => {
    const log = setup({ cvs: [cv('cv-2', 'Data CV'), cv('cv-1', 'Backend CV', true)] })
    renderModal()

    await pickSara()
    expect(await screen.findByText('Backend CV (default)')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    await waitFor(() => expect(log.requests).toHaveLength(1))
    expect(log.requests[0]).toEqual({
      job_id: 'j-1',
      endorser_id: 'u-sara',
      note: null,
      cv_id: 'cv-1',
    })
  })

  it('sends the one chosen instead', async () => {
    const log = setup({ cvs: [cv('cv-2', 'Data CV'), cv('cv-1', 'Backend CV', true)] })
    renderModal()

    await pickSara()
    await userEvent.click(await screen.findByRole('combobox', { name: 'The CV they can read' }))
    await userEvent.click(await screen.findByTitle('Data CV'))
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    await waitFor(() => expect(log.requests).toHaveLength(1))
    expect(log.requests[0].cv_id).toBe('cv-2')
  })

  it('sends none when the uploaded CV is chosen', async () => {
    const log = setup({ cvs: [cv('cv-1', 'Backend CV', true)] })
    renderModal()

    await pickSara()
    await userEvent.click(await screen.findByRole('combobox', { name: 'The CV they can read' }))
    await userEvent.click(await screen.findByTitle('My uploaded CV, if I have one'))
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    await waitFor(() => expect(log.requests).toHaveLength(1))
    expect(log.requests[0]).not.toHaveProperty('cv_id')
  })

  it('does not ask about a CV when there are none, and sends the request as before', async () => {
    const log = setup({ cvs: [] })
    renderModal()

    await pickSara()
    await screen.findByRole('button', { name: 'Send request' })
    await waitFor(() => expect(log.cvListAsked).toBe(1))
    expect(screen.queryByText('The CV they can read')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }))

    await waitFor(() => expect(log.requests).toHaveLength(1))
    expect(log.requests[0]).toEqual({ job_id: 'j-1', endorser_id: 'u-sara', note: null })
  })

  it('still sends the request when my CVs can not be loaded', async () => {
    const log = setup({ cvsFail: true })
    renderModal()

    await pickSara()
    await userEvent.click(await screen.findByRole('button', { name: 'Send request' }))

    await waitFor(() => expect(log.requests).toHaveLength(1))
    expect(screen.queryByText('The CV they can read')).not.toBeInTheDocument()
    expect(log.requests[0]).not.toHaveProperty('cv_id')
  })
})

describe('AskRecommendationModal - a note written by AI', () => {
  afterEach(restoreNetwork)

  it('fills the note box for you to edit, and sends nothing', async () => {
    const log = setup()
    renderModal()
    await pickSara()

    await userEvent.click(await screen.findByRole('button', { name: 'Write it with AI' }))

    await waitFor(() =>
      expect(screen.getByLabelText('Add a note (optional)')).toHaveValue(
        'Could you recommend me for this role?',
      ),
    )
    expect(log.drafts).toEqual([{ job_id: 'j-1', endorser_id: expect.any(String) }])
    expect(log.requests).toEqual([])
  })
})
