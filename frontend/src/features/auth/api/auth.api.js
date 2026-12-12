import { api } from '@/shared/api/client'
import { filenameFrom } from '@/shared/lib/saveBlob'

// Sent on every call that uses the refresh cookie (ADR 0034): a form on another
// site cannot add a custom header, so the backend can tell it is us.
const FROM_THE_APP = { 'X-Requested-With': 'patron' }

/** POST /api/v1/auth/register - creates the account. Returns the new user, no tokens. */
export async function register({ fullName, email, password, role }) {
  const response = await api.post('/api/v1/auth/register', {
    full_name: fullName,
    email,
    password,
    role,
  })
  return response.data
}

/**
 * POST /api/v1/auth/login - returns the access token. The refresh token is not in
 * the answer: the browser keeps it in an httpOnly cookie (ADR 0034).
 * `keepSignedIn` false makes it a session cookie, gone when the browser closes.
 */
export async function login({ email, password, keepSignedIn = true }) {
  const response = await api.post('/api/v1/auth/login', {
    email,
    password,
    keep_signed_in: keepSignedIn,
  })
  return response.data
}

/**
 * POST /api/v1/auth/refresh - the browser sends the refresh cookie and gets a new
 * one back. Returns a new access token. 401 means there is no sign-in left.
 */
export async function refreshSession() {
  const response = await api.post('/api/v1/auth/refresh', undefined, { headers: FROM_THE_APP })
  return response.data
}

/** POST /api/v1/auth/logout - ends this browser's sign-in on the server. */
export async function logout() {
  await api.post('/api/v1/auth/logout', undefined, { headers: FROM_THE_APP })
}

/** POST /api/v1/auth/logout-all - ends every sign-in of the account, on every device. */
export async function logoutEverywhere() {
  await api.post('/api/v1/auth/logout-all')
}

/**
 * GET /api/v1/auth/me. Takes the token explicitly: login calls it before the
 * token is in the store.
 */
export async function getCurrentUser(accessToken) {
  const response = await api.get('/api/v1/auth/me', {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
  return response.data
}

/** GET /api/v1/auth/linkedin/authorize - the LinkedIn consent URL (#25). */
export async function linkedinAuthorize() {
  const response = await api.get('/api/v1/auth/linkedin/authorize')
  return response.data
}

/** POST /api/v1/auth/role - adds a role (candidate, referrer or recruiter) to the account. */
export async function setRole(role) {
  const response = await api.post('/api/v1/auth/role', { role })
  return response.data
}

/**
 * POST /api/v1/auth/password-reset/request - always 202.
 */
export async function requestPasswordReset({ email }) {
  const response = await api.post('/api/v1/auth/password-reset/request', { email })
  return response.data
}

/**
 * POST /api/v1/auth/password-reset/confirm. 400 = bad token, 422 = bad password.
 */
export async function confirmPasswordReset({ token, newPassword }) {
  const response = await api.post('/api/v1/auth/password-reset/confirm', {
    token,
    new_password: newPassword,
  })
  return response.data
}

/**
 * POST /api/v1/auth/password/change. Ends every sign-in, this one included, and
 * starts a new one: returns the new access token, and the cookie is replaced.
 */
export async function changePassword({ currentPassword, newPassword }) {
  const response = await api.post('/api/v1/auth/password/change', {
    current_password: currentPassword,
    new_password: newPassword,
  })
  return response.data
}

/**
 * GET /api/v1/profile/me/export - everything Patron holds about the
 * signed-in user, as one JSON file ready to save (#225).
 *
 * @returns {Promise<{ blob: Blob, filename: string }>}
 */
export async function exportMyData() {
  const response = await api.get('/api/v1/profile/me/export', { responseType: 'blob' })
  return {
    blob: response.data,
    filename: filenameFrom(response.headers['content-disposition'], 'patron-data.json'),
  }
}

/**
 * DELETE /api/v1/profile/me - permanent. Asks for the password again - or,
 * with no password (a LinkedIn-only account), the account's own email (#225).
 *
 * @param {{ password?: string, email?: string }} payload
 */
export async function deleteMyAccount(payload) {
  await api.delete('/api/v1/profile/me', { data: payload })
}
