import {
  useInfiniteQuery,
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  acceptRecommendation,
  declineRecommendation,
  draftRecommendation,
  getRecommendation,
  listRecommendations,
  recommendSomeone,
  requestRecommendation,
  submitRecommendation,
  withdrawRecommendation,
} from '../api/recommendations.api'

// Matches the backend's default page size (recommendations.api.js).
const PAGE_SIZE = 20

export const recommendationKeys = {
  all: ['recommendations'],
  list: (params) => ['recommendations', 'list', params],
  infinite: (side) => ['recommendations', 'infinite', side],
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

/**
 * My recommendations, a page at a time, for "Load more" past the first 20.
 *
 * @param {'candidate' | 'endorser'} side
 */
export function useRecommendationsInfinite(side) {
  return useInfiniteQuery({
    queryKey: recommendationKeys.infinite(side),
    queryFn: ({ pageParam }) => listRecommendations({ side, limit: PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (lastPage, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
      return loaded < lastPage.total ? loaded : undefined
    },
  })
}

/**
 * How many need my answer right now - requests asking me to write one, and
 * offers waiting on my consent - the sidebar's badge.
 */
export function usePendingReviewCount() {
  const params = [
    { side: 'endorser', status: 'requested', limit: 1 },
    { side: 'candidate', status: 'awaiting_consent', limit: 1 },
  ]
  const results = useQueries({
    queries: params.map((p) => ({
      queryKey: recommendationKeys.list(p),
      queryFn: () => listRecommendations(p),
      select: (page) => page.total,
    })),
  })
  const isPending = results.some((result) => result.isPending)
  const total = results.reduce((sum, result) => sum + (result.data ?? 0), 0)
  return { data: isPending ? undefined : total, isPending }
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

/** `mutate({ jobId, endorserId, note, cvId? })` */
export const useRequestRecommendation = () => useRecommendationWrite(requestRecommendation)
/** `mutate({ jobId, candidateId, recommendation })` */
export const useRecommendSomeone = () => useRecommendationWrite(recommendSomeone)
/** `mutate({ id, recommendation })` */
export const useSubmitRecommendation = () =>
  useRecommendationWrite(({ id, recommendation }) => submitRecommendation(id, recommendation))
/** `mutate(id)` - the candidate agrees to be put forward (5B.4). */
export const useAcceptRecommendation = () => useRecommendationWrite(acceptRecommendation)
/** `mutate({ id, reason })` */
export const useDeclineRecommendation = () =>
  useRecommendationWrite(({ id, reason }) => declineRecommendation(id, reason))
/** `mutate(id)` */
export const useWithdrawRecommendation = () => useRecommendationWrite(withdrawRecommendation)

/** `mutate(id)` - a draft only, nothing is saved (#146). */
export function useDraftRecommendation() {
  return useMutation({ mutationFn: draftRecommendation })
}
