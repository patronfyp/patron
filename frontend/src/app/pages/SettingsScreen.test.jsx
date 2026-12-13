import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { useAuthStore } from '@/features/auth'
import { PROFILE } from '@/test/appData'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import SettingsScreen from './SettingsScreen'

const profile = {
  ...PROFILE,
  desired_roles: ['backend_engineer'],
  work_mode: 'hybrid',
  preferred_locations: ['Lahore'],
  salary_min: null,
  salary_max: null,
  available_from: null,
  open_to_referrers: true,
}

function renderAs(roles) {
  const patches = []
  fakeNetwork((config) => {
    if (config.method === 'patch') patches.push(JSON.parse(config.data))
    return ok(config, profile)
  })
  useAuthStore.setState({ user: { id: 'u-1', full_name: 'Ali', roles }, accessToken: 'a' })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AntApp>
        <MemoryRouter>
          <SettingsScreen />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
  return patches
}

afterEach(() => {
  restoreNetwork()
  useAuthStore.setState({ user: null, accessToken: null })
})

describe('SettingsScreen', () => {
  it('lets a candidate change their job preferences, and sends only those', async () => {
    const patches = renderAs(['candidate'])

    await userEvent.click(await screen.findByRole('button', { name: 'Save preferences' }))

    await waitFor(() => expect(patches).toHaveLength(1))
    expect(patches[0]).toMatchObject({
      desired_roles: ['backend_engineer'],
      work_mode: 'hybrid',
      preferred_locations: ['Lahore'],
    })
    expect(patches[0]).not.toHaveProperty('headline')
    expect(patches[0]).not.toHaveProperty('skills')
  })

  it('has no job preferences for someone who is not looking for a job', async () => {
    renderAs(['recruiter'])

    expect(screen.getByRole('button', { name: /change password/i })).toBeInTheDocument()
    expect(screen.queryByText('Job preferences')).not.toBeInTheDocument()
  })
})
