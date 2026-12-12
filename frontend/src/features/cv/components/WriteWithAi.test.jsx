import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp, Form } from 'antd'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { CvEditorContext } from '../lib/cvEditorContext'

import WriteWithAi from './WriteWithAi'

const RESULT = {
  summary: 'Backend developer who works with Python and Django.',
  entries: [
    {
      section: 'experience',
      index: 0,
      title: 'Backend Intern',
      before: ['Did the reports'],
      after: ['Built the reporting endpoint'],
    },
  ],
  questions: ['How many people used the reports at Backend Intern?'],
}

function renderPanel({ bullets = ['Did the reports'], saved = true, answer = RESULT } = {}) {
  const sent = []
  fakeNetwork((config) => {
    if (config.url === '/api/v1/ai/status') return ok(config, { available: true })
    sent.push(JSON.parse(config.data))
    return ok(config, answer)
  })
  const applyValue = vi.fn()
  const ensureSaved = vi.fn(async () => saved)

  function Harness() {
    const [form] = Form.useForm()
    return (
      <CvEditorContext.Provider value={{ cvId: 'cv-1', applyValue, ensureSaved }}>
        <Form form={form} initialValues={{ experience: [{ bullets }] }}>
          <Form.Item name={['experience', 0, 'bullets']} noStyle>
            <input aria-label="bullets" />
          </Form.Item>
          <WriteWithAi />
        </Form>
      </CvEditorContext.Provider>
    )
  }

  render(
    <QueryClientProvider client={new QueryClient()}>
      <AntApp>
        <Harness />
      </AntApp>
    </QueryClientProvider>,
  )
  return { sent, applyValue, ensureSaved }
}

const write = () => userEvent.click(screen.getByRole('button', { name: /Write my CV with AI/ }))

afterEach(restoreNetwork)

describe('WriteWithAi', () => {
  it('saves first, then shows each change next to what is there, and changes nothing', async () => {
    const { sent, applyValue, ensureSaved } = renderPanel()

    await write()

    expect(await screen.findByText(RESULT.summary)).toBeInTheDocument()
    expect(screen.getByText('Did the reports')).toBeInTheDocument()
    expect(screen.getByText('Built the reporting endpoint')).toBeInTheDocument()
    expect(ensureSaved).toHaveBeenCalled()
    expect(sent).toEqual([{ answers: [] }])
    expect(applyValue).not.toHaveBeenCalled()
  })

  it('does not ask the AI when the CV could not be saved', async () => {
    const { sent, ensureSaved } = renderPanel({ saved: false })

    await write()

    expect(ensureSaved).toHaveBeenCalled()
    expect(sent).toEqual([])
  })

  it('puts one suggestion, or all of them, into the CV', async () => {
    const { applyValue } = renderPanel()
    await write()

    await userEvent.click(await screen.findByRole('button', { name: 'Use all' }))

    expect(applyValue.mock.calls).toEqual([
      [['summary'], RESULT.summary],
      [['experience', 0, 'bullets'], RESULT.entries[0].after],
    ])
    expect(screen.getByText('Added to your CV.')).toBeInTheDocument()
  })

  it('does not overwrite bullets edited since the suggestion was made', async () => {
    const { applyValue } = renderPanel({ bullets: ['Something I typed later'] })
    await write()

    await userEvent.click(
      await screen.findByRole('button', { name: 'Use the new points for Backend Intern' }),
    )

    expect(await screen.findByText(/You changed “Backend Intern” since/)).toBeInTheDocument()
    expect(applyValue).not.toHaveBeenCalled()
  })

  it('sends the answers back for another pass', async () => {
    const { sent } = renderPanel()
    await write()
    const again = await screen.findByRole('button', { name: 'Write again with my answers' })
    expect(again).toBeDisabled()

    await userEvent.type(screen.getByLabelText(RESULT.questions[0]), 'About 40 staff')
    await userEvent.click(again)

    await screen.findByText(RESULT.summary)
    expect(sent.at(-1)).toEqual({
      answers: [{ question: RESULT.questions[0], answer: 'About 40 staff' }],
    })
  })
})
