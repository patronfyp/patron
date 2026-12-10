import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { useAuthStore } from '../store/authStore'

import SettingsPage from './SettingsPage'

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={['/settings']}>
          <Routes>
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/login" element={<div>Login screen</div>} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('SettingsPage - sign out everywhere', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: { id: 1, email: 'jane@example.com' }, accessToken: 'a' })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null, accessToken: null })
  })

  it('signs out of every device and sends the user to sign in', async () => {
    const user = userEvent.setup()
    const requests = fakeNetwork((config) => ok(config))
    renderPage()

    await user.click(screen.getByRole('button', { name: 'Log out everywhere' }))

    expect(await screen.findByText('Login screen')).toBeInTheDocument()
    expect(requests.map((request) => request.url)).toEqual(['/api/v1/auth/logout-all'])
    expect(useAuthStore.getState().user).toBeNull()
  })

  it('keeps the user signed in, and says so, when the server could not sign them out', async () => {
    const user = userEvent.setup()
    fakeNetwork(() => {
      throw new Error('network down')
    })
    renderPage()

    await user.click(screen.getByRole('button', { name: 'Log out everywhere' }))

    expect(await screen.findByText('Could not sign you out. Please try again.')).toBeInTheDocument()
    expect(useAuthStore.getState().user).not.toBeNull()
  })
})
