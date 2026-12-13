import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { PROFILE, STATUS } from '@/test/appData'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import CompletenessCard from './CompletenessCard'
import OpenToCard from './OpenToCard'
import ProfileRecommendations from './ProfileRecommendations'
import TrustStrip from './TrustStrip'

const TRUST = {
  recommendations: 1,
  referrals: 2,
  connections: 7,
  shown: [
    {
      id: 'e-1',
      recommender: { user_id: 'u-9', full_name: 'Sara Noman' },
      relationship: 'connection',
      recommendation: 'Ali ships tested services.',
      job_title: 'Backend Engineer',
      company_name: 'Nexa Labs',
      shown: false,
    },
  ],
  open_to: {
    desired_roles: ['backend_engineer'],
    work_mode: 'hybrid',
    preferred_locations: ['Lahore'],
    available_from: '2026-07-01',
  },
  in_common: ['university'],
}

function renderPart(part, respond = () => TRUST) {
  const sent = []
  fakeNetwork((config) => {
    if (config.method === 'put') {
      sent.push({ url: config.url, body: JSON.parse(config.data) })
      return ok(config, {})
    }
    return ok(config, respond(config))
  })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AntApp>
        <MemoryRouter>{part}</MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
  return sent
}

afterEach(restoreNetwork)

describe('TrustStrip', () => {
  it('shows the counts, what is verified and what you have in common', async () => {
    renderPart(<TrustStrip profile={{ user_id: 'u-2', university_verified: true }} />)

    expect(await screen.findByText('recommendation')).toBeInTheDocument()
    expect(screen.getByText('referrals')).toBeInTheDocument()
    expect(screen.getByText('connections')).toBeInTheDocument()
    expect(screen.getByText('Verified university')).toBeInTheDocument()
    expect(screen.getByText('Same university as you')).toBeInTheDocument()
    expect(screen.queryByText('Verified employer')).not.toBeInTheDocument()
  })
})

describe('TrustStrip links', () => {
  it('on your own profile, the counts lead to their pages', async () => {
    renderPart(<TrustStrip profile={{ user_id: 'u-1' }} isOwn />)

    expect(await screen.findByRole('link', { name: /connections/ })).toHaveAttribute(
      'href',
      '/connections',
    )
    expect(screen.getByRole('link', { name: /referrals/ })).toHaveAttribute(
      'href',
      '/referrals?tab=sent',
    )
    expect(screen.getByRole('button', { name: /recommendation/ })).toBeInTheDocument()
  })

  it('on someone else’s, their connections and referrals are only counts', async () => {
    renderPart(<TrustStrip profile={{ user_id: 'u-2' }} />)

    expect(await screen.findByText('connections')).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})

describe('ProfileRecommendations', () => {
  it('on your own profile, turns one on', async () => {
    const sent = renderPart(<ProfileRecommendations userId="u-1" isOwn />)

    const toggle = await screen.findByRole('switch', { name: /Sara Noman/ })
    expect(toggle).not.toBeChecked()
    await userEvent.click(toggle)

    await waitFor(() =>
      expect(sent).toEqual([{ url: '/api/v1/recommendations/e-1/profile', body: { show: true } }]),
    )
  })

  it('has no switch on someone else’s, and nothing when none is shown', async () => {
    renderPart(<ProfileRecommendations userId="u-2" isOwn={false} />)

    expect(await screen.findByText(/Ali ships tested services/)).toBeInTheDocument()
    expect(screen.queryByRole('switch')).not.toBeInTheDocument()
  })
})

describe('OpenToCard', () => {
  it('says what they are looking for', async () => {
    renderPart(<OpenToCard userId="u-2" />)

    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    expect(screen.getByText('Hybrid')).toBeInTheDocument()
    expect(screen.getByText('Lahore')).toBeInTheDocument()
    // The date has passed, so they can start now.
    expect(screen.getByText('Immediately')).toBeInTheDocument()
    expect(screen.queryByText('Expected salary')).not.toBeInTheDocument()
  })

  it('shows your salary on your own profile only, from your own record', async () => {
    renderPart(<OpenToCard userId="u-1" isOwn />, (config) =>
      config.url.endsWith('/profile/me') ? { salary_min: 150000, salary_max: 200000 } : TRUST,
    )

    expect(await screen.findByText(/PKR 150k – 200k/)).toHaveTextContent('only you see this')
  })

  it('is not there when the server sends nothing', async () => {
    renderPart(<OpenToCard userId="u-2" />, () => ({ ...TRUST, open_to: null }))

    await waitFor(() => expect(screen.queryByText('Open to')).not.toBeInTheDocument())
  })
})

describe('CompletenessCard', () => {
  it('lists what is missing, each leading to where it is done', async () => {
    renderPart(<CompletenessCard />, (config) =>
      config.url.includes('/verification/') ? STATUS : PROFILE,
    )

    await userEvent.click(await screen.findByRole('button', { name: /what’s missing/ }))
    expect(await screen.findByRole('link', { name: 'Upload your CV' })).toHaveAttribute(
      'href',
      '/profile/edit',
    )
    expect(screen.getByRole('heading', { name: /% complete/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Add a headline' })).not.toBeInTheDocument()
  })
})
