import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { api } from '@/shared/api/client'
import { fakeNetwork, ok, restoreNetwork, unauthorized } from '@/test/fakeNetwork'

import { useAuthStore } from '../store/authStore'

import { setupAuthClient } from './setupAuthClient'

beforeEach(() => {
  setupAuthClient()
})

afterEach(() => {
  restoreNetwork()
  useAuthStore.setState({ user: null, accessToken: null })
})

describe('setupAuthClient', () => {
  it('sends the access token that is held in the auth store', async () => {
    const requests = fakeNetwork((config) => ok(config))
    useAuthStore.setState({ accessToken: 'token-from-store' })

    await api.get('/anything')

    expect(requests[0].authorization).toBe('Bearer token-from-store')
  })

  it('asks for a new access token when a request gets a 401, and retries it', async () => {
    useAuthStore.setState({ accessToken: 'stale' })
    const requests = fakeNetwork((config) => {
      if (config.url === '/api/v1/auth/refresh') return ok(config, { access_token: 'fresh' })
      if (config.headers.get('Authorization') === 'Bearer fresh') return ok(config, { done: true })
      throw unauthorized(config)
    })

    const response = await api.get('/api/v1/jobs')

    expect(response.data).toEqual({ done: true })
    expect(useAuthStore.getState().accessToken).toBe('fresh')
    expect(requests.map((request) => request.url)).toEqual([
      '/api/v1/jobs',
      '/api/v1/auth/refresh',
      '/api/v1/jobs',
    ])
  })

  it('refreshes with the cookie, and the header that proves the call is ours', async () => {
    useAuthStore.setState({ accessToken: 'stale' })
    let refreshConfig
    fakeNetwork((config) => {
      if (config.url === '/api/v1/auth/refresh') {
        refreshConfig = config
        return ok(config, { access_token: 'fresh' })
      }
      if (config.headers.get('Authorization') === 'Bearer fresh') return ok(config, {})
      throw unauthorized(config)
    })

    await api.get('/api/v1/jobs')

    expect(refreshConfig.withCredentials).toBe(true)
    expect(refreshConfig.headers.get('X-Requested-With')).toBe('patron')
    expect(refreshConfig.data).toBeUndefined()
  })

  it('clears the session when there is no sign-in left to refresh', async () => {
    useAuthStore.setState({ user: { id: 1 }, accessToken: 'stale' })
    fakeNetwork((config) => {
      throw unauthorized(config)
    })

    await expect(api.get('/api/v1/jobs')).rejects.toMatchObject({ response: { status: 401 } })

    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null })
  })
})
