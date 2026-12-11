import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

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

describe('SettingsPage - download and delete (#225)', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: { id: 1, email: 'jane@example.com' }, accessToken: 'a' })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null, accessToken: null })
  })

  it('downloads the exported data', async () => {
    const user = userEvent.setup()
    const requests = fakeNetwork((config) =>
      ok(config, new Blob(['{"profile":{}}'], { type: 'application/json' })),
    )
    const clickSpy = vi.fn()
    HTMLAnchorElement.prototype.click = clickSpy
    renderPage()

    await user.click(screen.getByRole('button', { name: 'Download my data' }))

    expect(clickSpy).toHaveBeenCalled()
    expect(requests.map((request) => request.url)).toEqual(['/api/v1/profile/me/export'])
  })

  it('explains what goes, asks for the password, and signs the user out', async () => {
    const user = userEvent.setup()
    const requests = fakeNetwork((config) => ok(config))
    renderPage()

    await user.click(screen.getByRole('button', { name: 'Delete my account' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/This is permanent/)).toBeInTheDocument()

    await user.type(
      within(dialog).getByLabelText(/Password \(or your account email/),
      'my-password',
    )
    await user.click(within(dialog).getByRole('button', { name: 'Delete my account' }))

    expect(await screen.findByText('Login screen')).toBeInTheDocument()
    expect(requests).toHaveLength(1)
    expect(requests[0].url).toBe('/api/v1/profile/me')
    expect(useAuthStore.getState().user).toBeNull()
  })

  it('shows the wrong-password error and keeps the user signed in', async () => {
    const user = userEvent.setup()
    fakeNetwork(() => {
      const error = new Error('bad')
      error.response = {
        status: 400,
        data: { detail: 'That does not match. Nothing was deleted.' },
      }
      throw error
    })
    renderPage()

    await user.click(screen.getByRole('button', { name: 'Delete my account' }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(/Password \(or your account email/), 'wrong')
    await user.click(within(dialog).getByRole('button', { name: 'Delete my account' }))

    expect(await screen.findByText('That does not match. Nothing was deleted.')).toBeInTheDocument()
    expect(useAuthStore.getState().user).not.toBeNull()
  })
})
