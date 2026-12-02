import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  declineRecommendation,
  draftRecommendation,
  getRecommendation,
  listRecommendations,
  requestRecommendation,
  submitRecommendation,
  withdrawRecommendation,
} from '../api/recommendations.api'

export const recommendationKeys = {
  all: ['recommendations'],
  list: (params) => ['recommendations', 'list', params],
  detail: (id) => ['recommendations', 'detail', id],
}

/**
 * My recommendations, one page: the ones about me (`side: 'candidate'`), or
 * the ones I'm asked to write (`side: 'endorser'`).
 *
 * @param {{ side: 'candidate' | 'endorser', status?: string, limit?: number, offset?: number }} params
 */
export function useRecommendationsList(params) {
  return useQuery({
    queryKey: recommendationKeys.list(params),
    queryFn: () => listRecommendations(params),
  })
}

/** How many are waiting for my answer - the sidebar's badge. */
export function usePendingReviewCount() {
  return useQuery({
    queryKey: recommendationKeys.list({ side: 'endorser', status: 'requested', limit: 1 }),
    queryFn: () => listRecommendations({ side: 'endorser', status: 'requested', limit: 1 }),
    select: (page) => page.total,
  })
}

/** One recommendation, for the detail/review page. */
export function useRecommendation(id) {
  return useQuery({
    queryKey: recommendationKeys.detail(id),
    queryFn: () => getRecommendation(id),
    enabled: Boolean(id),
  })
}

function useRecommendationWrite(mutationFn) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (recommendation) => {
      // Set directly rather than invalidating: invalidating the detail query
      // too would refetch it immediately after, racing the write.
      queryClient.setQueryData(recommendationKeys.detail(recommendation.id), recommendation)
      queryClient.invalidateQueries({ queryKey: ['recommendations', 'list'] })
    },
  })
}

/** `mutate({ jobId, endorserId, note })` */
export const useRequestRecommendation = () => useRecommendationWrite(requestRecommendation)
/** `mutate({ id, recommendation })` */
export const useSubmitRecommendation = () =>
  useRecommendationWrite(({ id, recommendation }) => submitRecommendation(id, recommendation))
/** `mutate({ id, reason })` */
export const useDeclineRecommendation = () =>
  useRecommendationWrite(({ id, reason }) => declineRecommendation(id, reason))
/** `mutate(id)` */
export const useWithdrawRecommendation = () => useRecommendationWrite(withdrawRecommendation)

/** `mutate(id)` - a draft only, nothing is saved (#146). */
export function useDraftRecommendation() {
  return useMutation({ mutationFn: draftRecommendation })
}
