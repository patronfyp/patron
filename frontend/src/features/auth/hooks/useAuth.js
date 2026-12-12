import { useEffect, useRef, useState } from 'react'

import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'

import {
  changePassword,
  confirmPasswordReset,
  deleteMyAccount,
  exportMyData,
  getCurrentUser,
  linkedinAuthorize,
  login,
  logout,
  logoutEverywhere,
  refreshSession,
  register,
  requestPasswordReset,
  setRole,
} from '../api/auth.api'
import { useAuthStore } from '../store/authStore'

/**
 * Register, then log in with the same credentials - /register returns no tokens.
 */
export function useRegister() {
  const setSession = useAuthStore((state) => state.setSession)

  return useMutation({
    mutationFn: async (payload) => {
      const user = await register(payload)
      const { access_token: accessToken } = await login({
        email: payload.email,
        password: payload.password,
      })
      setSession({ user, accessToken })
    },
  })
}

// Login returns only the access token, so the user is fetched after. `keepSignedIn`
// goes to the server (a persistent or a session cookie) and stays in the browser too.
export function useLogin() {
  const setSession = useAuthStore((state) => state.setSession)

  return useMutation({
    mutationFn: async ({ keepSignedIn, ...payload }) => {
      const { access_token: accessToken } = await login({ ...payload, keepSignedIn })
      const user = await getCurrentUser(accessToken)
      setSession({ user, accessToken, keepSignedIn })
    },
  })
}

// Fetches the consent URL, then hands the browser off to LinkedIn entirely -
// there is nothing left to render once this resolves.
export function useLinkedInAuthorize() {
  return useMutation({
    mutationFn: async () => {
      const { authorize_url: authorizeUrl } = await linkedinAuthorize()
      window.location.href = authorizeUrl
    },
  })
}

// Adds a role - a LinkedIn sign-up's first one. The session is unchanged.
export function useSetRole() {
  const setUser = useAuthStore((state) => state.setUser)

  return useMutation({
    mutationFn: (role) => setRole(role),
    onSuccess: (user) => setUser(user),
  })
}

// #50 always answers 202 whether or not the email has an account - this hook
// has nothing to branch on either, it just reports success or a real failure.
export function useRequestPasswordReset() {
  return useMutation({ mutationFn: requestPasswordReset })
}

// #50's /confirm sets the password and invalidates the token in one call -
// nothing in the store changes, the user still has to sign in afterwards.
export function useConfirmPasswordReset() {
  return useMutation({ mutationFn: confirmPasswordReset })
}

// A password change ends every sign-in and starts a new one here: the new access
// token is swapped in, and the cookie was replaced by the answer itself.
export function useChangePassword() {
  const setAccessToken = useAuthStore((state) => state.setAccessToken)

  return useMutation({
    mutationFn: (payload) => changePassword(payload),
    onSuccess: ({ access_token: accessToken }) => setAccessToken(accessToken),
  })
}

// Ends this browser's sign-in on the server, then here. If the server cannot be
// reached the user is still signed out of this browser.
export function useLogout() {
  const clearSession = useAuthStore((state) => state.clearSession)
  const navigate = useNavigate()

  return async () => {
    try {
      await logout()
    } catch {
      // The browser forgets the session either way.
    }
    clearSession()
    navigate('/login', { replace: true })
  }
}

// "Log out everywhere": every device, this one included. Unlike logout this must
// reach the server, so a failure is reported and the user stays signed in.
export function useLogoutEverywhere() {
  const clearSession = useAuthStore((state) => state.clearSession)
  const navigate = useNavigate()

  return useMutation({
    mutationFn: logoutEverywhere,
    onSuccess: () => {
      clearSession()
      navigate('/login', { replace: true })
    },
  })
}

/** `mutate()` - everything Patron holds, downloaded as a file (#225). */
export function useExportMyData() {
  return useMutation({ mutationFn: () => exportMyData() })
}

// Deleting the account ends every session server-side (the response clears the
// refresh cookie), so the caller just forgets the session here and leaves.
export function useDeleteMyAccount() {
  const clearSession = useAuthStore((state) => state.clearSession)
  const navigate = useNavigate()

  return useMutation({
    mutationFn: (payload) => deleteMyAccount(payload),
    onSuccess: () => {
      clearSession()
      navigate('/login', { replace: true })
    },
  })
}

/**
 * On app load, ask the server for the session (ADR 0034): the browser sends the
 * refresh cookie and gets an access token back. Returns false until that's done.
 */
export function useSessionBootstrap() {
  // Nobody remembered means there is nothing to restore - decide that
  // synchronously so the effect below only ever runs for the async case.
  const [isReady, setIsReady] = useState(() => !useAuthStore.getState().user)

  // A ref, so StrictMode's second effect run doesn't refresh twice.
  const hasStarted = useRef(false)

  useEffect(() => {
    if (isReady || hasStarted.current) return
    hasStarted.current = true

    const { setAccessToken, clearSession } = useAuthStore.getState()

    refreshSession()
      .then(({ access_token: accessToken }) => setAccessToken(accessToken))
      .catch(() => clearSession())
      .finally(() => setIsReady(true))
  }, [isReady])

  return isReady
}
