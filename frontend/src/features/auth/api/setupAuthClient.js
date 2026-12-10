import { configureAuthClient } from '@/shared/api/client'

import { useAuthStore } from '../store/authStore'

import { refreshSession } from './auth.api'

/** Connects the shared API client to this feature's session. Call once at startup. */
export function setupAuthClient() {
  configureAuthClient({
    getAccessToken: () => useAuthStore.getState().accessToken,

    // The refresh token is a cookie the browser sends itself (ADR 0034).
    refresh: async () => {
      const { access_token: accessToken } = await refreshSession()
      useAuthStore.getState().setAccessToken(accessToken)
      return accessToken
    },

    // ProtectedRoute watches the store, so clearing it is what sends the user to /login.
    onAuthFailure: () => useAuthStore.getState().clearSession(),
  })
}
