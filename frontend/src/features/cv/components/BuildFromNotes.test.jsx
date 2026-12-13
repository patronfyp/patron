import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp, Form } from 'antd'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { CvEditorContext } from '../lib/cvEditorContext'
import { mergeEntries, mergeSkills } from '../lib/mergeBuilt'

import BuildFromNotes from './BuildFromNotes'

const NOTES = 'I interned at Nexa Labs and built a reporting API in Django.'
const DRAFT = {
  summary: 'Backend developer who works with Django.',
  experience: [
    { title: 'Backend Intern', organisation: 'Nexa Labs', bullets: ['Built a reporting API'] },
  ],
  projects: [],
  skills: ['Django', 'Python'],
}

function renderPanel(answer = DRAFT) {
  const sent = []
  fakeNetwork((config) => {
    sent.push(JSON.parse(config.data))
    return ok(config, answer)
  })
  const applyValue = vi.fn()

  function Harness() {
    const [form] = Form.useForm()
    return (
      <CvEditorContext.Provider value={{ cvId: 'cv-1', applyValue, ensureSaved: async () => true }}>
        <Form form={form} initialValues={{ skills: ['Python'], experience: [] }}>
          <Form.Item name="skills" noStyle>
            <input aria-label="skills" />
          </Form.Item>
          <Form.Item name="experience" noStyle>
            <input aria-label="experience" />
          </Form.Item>
          <BuildFromNotes />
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
  return { sent, applyValue }
}

const build = () => userEvent.click(screen.getByRole('button', { name: /Build my CV from this/ }))
const type = (text) => userEvent.type(screen.getByLabelText(/tell me what you have done/i), text)

afterEach(restoreNetwork)

describe('BuildFromNotes', () => {
  it('waits for enough words', async () => {
    renderPanel()
    await type('hi')

    expect(screen.getByRole('button', { name: /Build my CV from this/ })).toBeDisabled()
  })

  it('shows the draft first and changes nothing until it is added', async () => {
    const { sent, applyValue } = renderPanel()
    await type(NOTES)
    await build()

    expect(await screen.findByText('Built a reporting API')).toBeInTheDocument()
    expect(screen.getByText('Backend Intern · Nexa Labs')).toBeInTheDocument()
    expect(sent).toEqual([{ notes: NOTES }])
    expect(applyValue).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Add to my CV' }))

    expect(applyValue.mock.calls).toEqual([
      [['experience'], DRAFT.experience],
      [['skills'], ['Python', 'Django']],
      [['summary'], DRAFT.summary],
    ])
    expect(screen.getByText(/Added to your CV/)).toBeInTheDocument()
  })

  it('asks for more when nothing could be made of it', async () => {
    renderPanel({ summary: null, experience: [], projects: [], skills: [] })
    await type(NOTES)
    await build()

    expect(await screen.findByText(/Tell me a bit more/)).toBeInTheDocument()
  })
})

describe('merging what was built', () => {
  it('replaces the bare entry from the profile and keeps what was written', () => {
    const bare = { title: 'Intern', organisation: 'Nexa Labs', bullets: [] }
    const written = { title: 'Tutor', organisation: 'NUST', bullets: ['Taught 20 students'] }

    expect(mergeEntries([bare, written], DRAFT.experience)).toEqual([written, ...DRAFT.experience])
  })

  it('adds only the skills that are new', () => {
    expect(mergeSkills(['python'], ['Python', 'Django'])).toEqual(['python', 'Django'])
  })
})
