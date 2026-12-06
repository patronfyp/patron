import { useQuery } from '@tanstack/react-query'

import { listReceivedRecommendations } from '../api/received.api'

/** The recommendations about me that can go on a CV (#174). */
export function useReceivedRecommendations() {
  return useQuery({
    queryKey: ['cvs', 'received-recommendations'],
    queryFn: listReceivedRecommendations,
  })
}
