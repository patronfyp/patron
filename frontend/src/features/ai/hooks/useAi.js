import { useQuery } from '@tanstack/react-query'

import { getAiStatus } from '../api/ai.api'

export const AI_STATUS_KEY = ['ai', 'status']

/**
 * Whether to offer AI buttons at all (#140). `false` when no provider is
 * configured; even when `true`, one call can still 503 if it's unavailable.
 */
export function useAiStatus() {
  return useQuery({
    queryKey: AI_STATUS_KEY,
    queryFn: getAiStatus,
    // A provider outage doesn't need a near-instant reflection in the UI.
    staleTime: 5 * 60 * 1000,
    select: (status) => status.available,
  })
}
