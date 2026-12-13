import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { getProfilePortfolio } from '../api/portfolio.api'
import { getPublicProfile } from '../api/profile.api'
import { getProfileTrust, setShownOnProfile } from '../api/trust.api'

export const profileKeys = {
  all: ['profile'],
  public: (userId) => ['profile', 'public', userId],
}

// The app-wide default retries once; that is right for a dropped connection but
// pointless for "no such user" or a malformed id, which will answer the same.
const retryUnlessClientError = (failureCount, error) => {
  const status = error?.response?.status
  if (status >= 400 && status < 500) return false
  return failureCount < 1
}

/**
 * Someone's public profile.
 *
 * @param {string | undefined} userId - the `:userId` from the URL; nothing is fetched until it is set
 */
export function usePublicProfile(userId) {
  return useQuery({
    queryKey: profileKeys.public(userId),
    queryFn: () => getPublicProfile(userId),
    enabled: Boolean(userId),
    retry: retryUnlessClientError,
  })
}

/** Why to trust the person: counts, shown recommendations, open to, in common. */
export function useProfileTrust(userId) {
  return useQuery({
    queryKey: [...profileKeys.all, 'trust', userId],
    queryFn: () => getProfileTrust(userId),
    enabled: Boolean(userId),
    retry: retryUnlessClientError,
  })
}

/** `mutate({ id, show })` - then the profile's recommendations are read again. */
export function useShowOnProfile(userId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setShownOnProfile,
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: [...profileKeys.all, 'trust', userId] }),
  })
}

/** The CV sections behind a profile; empty when its owner keeps them private. */
export function useProfilePortfolio(userId) {
  return useQuery({
    queryKey: [...profileKeys.all, 'portfolio', userId],
    queryFn: () => getProfilePortfolio(userId),
    enabled: Boolean(userId),
    retry: retryUnlessClientError,
  })
}
