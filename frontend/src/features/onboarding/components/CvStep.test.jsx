import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { afterEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import CvStep from './CvStep'

const PROFILE_URL = '/api/v1/profile/me'
const REVIEW_URL = '/api/v1/profile/me/cv/review'

const PROFILE = {
  cv: { filename: 'cv.pdf', size_bytes: 20_000, uploaded_at: '2026-11-20T00:00:00Z' },
  skills: ['Python'],
}

const REVIEW = {
  ats_score: 72,
  ats_checks: [
    { label: 'Summary section', points: 0, max_points: 10, tip: 'Add a summary.' },
    { label: 'Length', points: 15, max_points: 15, tip: null },
  ],
  weak_sections: ['No professional summary'],
  missing_keywords: ['Docker'],
  formatting_issues: ['Dates are inconsistent'],
  suggested_skills: ['React', 'SQL'],
}

function setup({
  aiAvailable = true,
  profile = PROFILE,
  reviewStatus = 200,
  saveStatus = 200,
} = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, data: config.data })
    if (config.url === '/api/v1/ai/status') {
      return ok(config, { available: aiAvailable })
    }
    if (config.url === REVIEW_URL && config.method === 'post') {
      if (reviewStatus !== 200) {
        const error = new Error('failed')
        error.response = { status: reviewStatus, data: {} }
        throw error
      }
      return ok(config, REVIEW)
    }
    if (config.url === PROFILE_URL && config.method === 'patch') {
      if (saveStatus !== 200) {
        const error = new Error('failed')
        error.response = { status: saveStatus, data: {} }
        throw error
      }
      const body = JSON.parse(config.data)
      return ok(config, { ...profile, ...body })
    }
    return ok(config, {})
  })
  return calls
}

function renderStep(profile = PROFILE) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <CvStep profile={profile} />
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('CvStep', () => {
  afterEach(() => restoreNetwork())

  it('offers AI feedback for an uploaded PDF', async () => {
    setup()
    renderStep()

    expect(await screen.findByRole('button', { name: 'Get AI feedback' })).toBeInTheDocument()
  })

  it('does not offer it when AI is unavailable', async () => {
    setup({ aiAvailable: false })
    renderStep()

    await screen.findByText('cv.pdf')
    expect(screen.queryByRole('button', { name: 'Get AI feedback' })).not.toBeInTheDocument()
  })

  it('does not offer it for a DOCX CV', async () => {
    const profile = { ...PROFILE, cv: { ...PROFILE.cv, filename: 'cv.docx' } }
    setup({ profile })
    renderStep(profile)

    await screen.findByText('cv.docx')
    expect(screen.queryByRole('button', { name: 'Get AI feedback' })).not.toBeInTheDocument()
  })

  it('shows the review, and adds a suggested skill on request', async () => {
    const user = userEvent.setup()
    const calls = setup()
    renderStep()

    await user.click(await screen.findByRole('button', { name: 'Get AI feedback' }))

    expect(await screen.findByText('ATS score: 72/100')).toBeInTheDocument()
    expect(screen.getByText('Add a summary.')).toBeInTheDocument()
    expect(screen.getByText('No professional summary')).toBeInTheDocument()
    expect(screen.getByText('Docker')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Add React to my skills' }))

    const patch = calls.find((call) => call.url === PROFILE_URL && call.method === 'patch')
    expect(JSON.parse(patch.data)).toEqual({ skills: ['Python', 'React'] })
    expect(screen.queryByRole('button', { name: 'Add React to my skills' })).not.toBeInTheDocument()
  })

  it('keeps a suggested skill on offer when saving it fails', async () => {
    setup({ saveStatus: 500 })
    renderStep()

    await userEvent.click(await screen.findByRole('button', { name: 'Get AI feedback' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Add React to my skills' }))

    expect(
      await screen.findByText('Could not add that skill. Please try again.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Add React to my skills/ })).toBeInTheDocument()
  })

  it('shows a friendly message when the AI limit is hit', async () => {
    const user = userEvent.setup()
    setup({ reviewStatus: 429 })
    renderStep()

    await user.click(await screen.findByRole('button', { name: 'Get AI feedback' }))

    expect(
      await screen.findByText("You've reached the AI limit for now. Try again in a while."),
    ).toBeInTheDocument()
  })
})
