import { StrictMode } from 'react'

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { fakeNetwork, ok, restoreNetwork, unauthorized } from '@/test/fakeNetwork'

import { setupAuthClient } from '../api/setupAuthClient'
import { useAuthStore } from '../store/authStore'

import { useChangePassword, useLogout, useLogoutEverywhere, useSessionBootstrap } from './useAuth'

// The real client, wired to the real store, as the app does at startup.
beforeEach(() => {
  setupAuthClient()
})

afterEach(() => {
  restoreNetwork()
  useAuthStore.setState({ user: null, accessToken: null, keepSignedIn: true })
})

function wrapper({ children }) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  )
}

const networkDown = () => new Error('network down')

describe('useSessionBootstrap', () => {
  it('is ready straight away, without a request, when nobody was signed in', () => {
    const requests = fakeNetwork((config) => ok(config))

    const { result } = renderHook(() => useSessionBootstrap())

    expect(result.current).toBe(true)
    expect(requests).toHaveLength(0)
  })

  it('asks the server for the session of the remembered user, then becomes ready', async () => {
    useAuthStore.setState({ user: { id: 1 } })
    const requests = fakeNetwork((config) => ok(config, { access_token: 'fresh-access' }))

    const { result } = renderHook(() => useSessionBootstrap())

    expect(result.current).toBe(false)
    await waitFor(() => expect(result.current).toBe(true))
    expect(requests.map((request) => request.url)).toEqual(['/api/v1/auth/refresh'])
    expect(useAuthStore.getState().accessToken).toBe('fresh-access')
  })

  it('sends the cookie, and the header that proves the call is the app’s', async () => {
    useAuthStore.setState({ user: { id: 1 } })
    let sent
    fakeNetwork((config) => {
      sent = config
      return ok(config, { access_token: 'fresh-access' })
    })

    const { result } = renderHook(() => useSessionBootstrap())

    await waitFor(() => expect(result.current).toBe(true))
    expect(sent.withCredentials).toBe(true)
    expect(sent.headers.get('X-Requested-With')).toBe('patron')
    expect(sent.data).toBeUndefined()
  })

  it('clears the session and becomes ready when the server has no sign-in left', async () => {
    useAuthStore.setState({ user: { id: 1 } })
    fakeNetwork((config) => {
      throw unauthorized(config)
    })

    const { result } = renderHook(() => useSessionBootstrap())

    await waitFor(() => expect(result.current).toBe(true))
    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null })
  })

  // React runs every effect twice in development StrictMode. A refresh token works
  // once, so a second request with the same cookie would look like a stolen copy.
  it('sends only one refresh request under StrictMode', async () => {
    useAuthStore.setState({ user: { id: 1 } })
    const requests = fakeNetwork((config) => ok(config, { access_token: 'fresh-access' }))

    const { result } = renderHook(() => useSessionBootstrap(), { wrapper: StrictMode })

    await waitFor(() => expect(result.current).toBe(true))
    expect(requests).toHaveLength(1)
  })
})

describe('useChangePassword', () => {
  it('swaps in the new access token, keeping the same user and choice', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'jane@example.com' },
      accessToken: 'old-access',
      keepSignedIn: false,
    })
    let body
    fakeNetwork((config) => {
      body = JSON.parse(config.data)
      return ok(config, { access_token: 'new-access', token_type: 'bearer' })
    })

    const { result } = renderHook(() => useChangePassword(), { wrapper })
    await act(() =>
      result.current.mutateAsync({ currentPassword: 'old-pw', newPassword: 'new-pw-123' }),
    )

    expect(body).toEqual({ current_password: 'old-pw', new_password: 'new-pw-123' })
    expect(useAuthStore.getState()).toMatchObject({
      user: { id: 1, email: 'jane@example.com' },
      accessToken: 'new-access',
      keepSignedIn: false,
    })
  })
})

describe('useLogout', () => {
  it('ends the sign-in on the server, then here', async () => {
    useAuthStore.setState({ user: { id: 1 }, accessToken: 'access' })
    let sent
    const requests = fakeNetwork((config) => {
      sent = config
      return ok(config)
    })
    const { result } = renderHook(() => useLogout(), { wrapper })

    await act(() => result.current())

    expect(requests.map((request) => request.url)).toEqual(['/api/v1/auth/logout'])
    expect(sent.headers.get('X-Requested-With')).toBe('patron')
    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null })
  })

  it('still signs out of this browser when the server cannot be reached', async () => {
    useAuthStore.setState({ user: { id: 1 }, accessToken: 'access' })
    fakeNetwork(() => {
      throw networkDown()
    })
    const { result } = renderHook(() => useLogout(), { wrapper })

    await act(() => result.current())

    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null })
  })
})

describe('useLogoutEverywhere', () => {
  it('signs out here once the server has ended every sign-in', async () => {
    useAuthStore.setState({ user: { id: 1 }, accessToken: 'access' })
    const requests = fakeNetwork((config) => ok(config))
    const { result } = renderHook(() => useLogoutEverywhere(), { wrapper })

    await act(() => result.current.mutateAsync())

    expect(requests.map((request) => request.url)).toEqual(['/api/v1/auth/logout-all'])
    expect(requests[0].authorization).toBe('Bearer access')
    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null })
  })

  it('keeps the user signed in when the server could not end them', async () => {
    useAuthStore.setState({ user: { id: 1 }, accessToken: 'access' })
    fakeNetwork(() => {
      throw networkDown()
    })
    const { result } = renderHook(() => useLogoutEverywhere(), { wrapper })

    await act(() => result.current.mutateAsync().catch(() => {}))

    expect(useAuthStore.getState()).toMatchObject({ user: { id: 1 }, accessToken: 'access' })
  })
})
