import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { useAuthStore } from './authStore'

const STORAGE_KEY = 'patron-auth'

// Best-effort: some jsdom setups have no localStorage.
function clearBrowserStorage() {
  try {
    localStorage.clear()
    sessionStorage.clear()
  } catch {
    // Nothing to clear if storage was never reachable.
  }
}

describe('useAuthStore - keep me signed in (#71)', () => {
  beforeEach(clearBrowserStorage)

  afterEach(() => {
    useAuthStore.setState({ user: null, accessToken: null, keepSignedIn: true })
    clearBrowserStorage()
  })

  it('remembers the user in localStorage when keepSignedIn is true', () => {
    useAuthStore.getState().setSession({
      user: { id: 1, email: 'jane@example.com' },
      accessToken: 'access-1',
      keepSignedIn: true,
    })

    expect(localStorage.getItem(STORAGE_KEY)).toContain('jane@example.com')
    expect(sessionStorage.getItem(STORAGE_KEY)).toBeNull()
  })

  it('remembers the user in sessionStorage, not localStorage, when keepSignedIn is false', () => {
    useAuthStore.getState().setSession({
      user: { id: 1, email: 'jane@example.com' },
      accessToken: 'access-1',
      keepSignedIn: false,
    })

    expect(sessionStorage.getItem(STORAGE_KEY)).toContain('jane@example.com')
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull()
  })

  it('defaults keepSignedIn to true for callers that never pass it (register, LinkedIn, ...)', () => {
    useAuthStore.getState().setSession({ user: { id: 1 }, accessToken: 'access-1' })

    expect(localStorage.getItem(STORAGE_KEY)).not.toBeNull()
    expect(sessionStorage.getItem(STORAGE_KEY)).toBeNull()
  })

  // ADR 0034: the refresh token is an httpOnly cookie, and the access token is
  // only ever in memory. Nothing a page script could steal is written down.
  it('never writes a token to browser storage', () => {
    useAuthStore.getState().setSession({
      user: { id: 1 },
      accessToken: 'access-1',
      keepSignedIn: true,
    })

    const stored = localStorage.getItem(STORAGE_KEY)
    expect(stored).not.toContain('access-1')
    expect(stored).not.toMatch(/refresh/i)
    expect(useAuthStore.getState()).not.toHaveProperty('refreshToken')
  })

  it('clears both storages on logout', () => {
    useAuthStore.getState().setSession({
      user: { id: 1 },
      accessToken: 'access-1',
      keepSignedIn: false,
    })

    useAuthStore.getState().clearSession()

    expect(localStorage.getItem(STORAGE_KEY)).toBeNull()
    expect(sessionStorage.getItem(STORAGE_KEY)).toBeNull()
  })
})
