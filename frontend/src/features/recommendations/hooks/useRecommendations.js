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
  explainRecommenders,
  explainReferrers,
  getRecommenderSuggestions,
  getReferralOptions,
  listRecommendations,
  recommendSomeone,
  draftRequestNote,
  requestRecommendation,
  submitRecommendation,
  withdrawRecommendation,
} from '../api/recommendations.api'
import { RECOMMENDATION } from '../lib/kinds'

// Matches the backend's default page size (recommendations.api.js).
const PAGE_SIZE = 20

// Every hook takes a `kind` last (recommendations by default); the kind's path
// starts its query keys, so the two never share a cache entry.
export const recommendationKeys = {
  all: ['recommendations'],
  list: (params, kind = RECOMMENDATION) => [kind.path, 'list', params],
  infinite: (side, kind = RECOMMENDATION) => [kind.path, 'infinite', side],
  detail: (id, kind = RECOMMENDATION) => [kind.path, 'detail', id],
}

/**
 * Mine, one page: the ones about me (`side: 'candidate'`), or the ones I'm
 * asked to write (`side: 'endorser'`).
 *
 * @param {{ side: 'candidate' | 'endorser', status?: string, limit?: number, offset?: number }} params
 */
export function useRecommendationsList(params, kind = RECOMMENDATION) {
  return useQuery({
    queryKey: recommendationKeys.list(params, kind),
    queryFn: () => listRecommendations(params, kind),
  })
}

/**
 * Mine, a page at a time, for "Load more" past the first 20.
 *
 * @param {'candidate' | 'endorser'} side
 */
export function useRecommendationsInfinite(side, kind = RECOMMENDATION) {
  return useInfiniteQuery({
    queryKey: recommendationKeys.infinite(side, kind),
    queryFn: ({ pageParam }) =>
      listRecommendations({ side, limit: PAGE_SIZE, offset: pageParam }, kind),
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

/** One, for the detail/review page. */
export function useRecommendation(id, kind = RECOMMENDATION) {
  return useQuery({
    queryKey: recommendationKeys.detail(id, kind),
    queryFn: () => getRecommendation(id, kind),
    enabled: Boolean(id),
  })
}

function useRecommendationWrite(mutationFn, kind) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (recommendation) => {
      // Set directly rather than invalidating: invalidating the detail query
      // too would refetch it immediately after, racing the write.
      queryClient.setQueryData(recommendationKeys.detail(recommendation.id, kind), recommendation)
      queryClient.invalidateQueries({ queryKey: [kind.path, 'list'] })
    },
  })
}

/** `mutate({ jobId, endorserId })` -> `{ note }`, to edit before sending */
export const useDraftRequestNote = (kind = RECOMMENDATION) =>
  useMutation({ mutationFn: (values) => draftRequestNote(values, kind) })

/** `mutate({ jobId, endorserId, note, cvId? })` */
export const useRequestRecommendation = (kind = RECOMMENDATION) =>
  useRecommendationWrite((values) => requestRecommendation(values, kind), kind)
/** `mutate({ jobId, candidateId, recommendation })` */
export const useRecommendSomeone = (kind = RECOMMENDATION) =>
  useRecommendationWrite((values) => recommendSomeone(values, kind), kind)
/** `mutate({ id, recommendation })` */
export const useSubmitRecommendation = (kind = RECOMMENDATION) =>
  useRecommendationWrite(
    ({ id, recommendation }) => submitRecommendation(id, recommendation, kind),
    kind,
  )
/** `mutate(id)` - the candidate agrees to be put forward (5B.4). */
export const useAcceptRecommendation = (kind = RECOMMENDATION) =>
  useRecommendationWrite((id) => acceptRecommendation(id, kind), kind)
/** `mutate({ id, reason })` */
export const useDeclineRecommendation = (kind = RECOMMENDATION) =>
  useRecommendationWrite(({ id, reason }) => declineRecommendation(id, reason, kind), kind)
/** `mutate(id)` */
export const useWithdrawRecommendation = (kind = RECOMMENDATION) =>
  useRecommendationWrite((id) => withdrawRecommendation(id, kind), kind)

/** `mutate(id)` - a draft only, nothing is saved (#146). */
export function useDraftRecommendation(kind = RECOMMENDATION) {
  return useMutation({ mutationFn: (id) => draftRecommendation(id, kind) })
}

/** My connections for this job, the likeliest recommenders first (Module 10.8). */
export function useRecommenderSuggestions(params, { enabled = true } = {}) {
  return useQuery({
    queryKey: ['recommendations', 'suggestions', params],
    queryFn: () => getRecommenderSuggestions(params),
    enabled: enabled && Boolean(params.jobId),
  })
}

/**
 * The AI's sentence for each best-fit connection of this job, by user id. It is
 * an extra: nothing waits on it, it is asked once per list (the server caches
 * it too) and a failure only leaves the plain reasons showing.
 */
export function useRecommenderReasons(jobId, { enabled = true } = {}) {
  return useQuery({
    queryKey: ['recommendations', 'suggestions', 'explain', jobId],
    queryFn: () => explainRecommenders(jobId),
    enabled: enabled && Boolean(jobId),
    select: (data) => Object.fromEntries(data.items.map((item) => [item.user_id, item.reason])),
    retry: false,
    staleTime: Infinity,
  })
}

/** The same for the people who can refer me for this job (Module 10.9). */
export function useReferrerReasons(jobId, { enabled = true } = {}) {
  return useQuery({
    queryKey: ['referrals', 'options', 'explain', jobId],
    queryFn: () => explainReferrers(jobId),
    enabled: enabled && Boolean(jobId),
    select: (data) => Object.fromEntries(data.items.map((item) => [item.user_id, item.reason])),
    retry: false,
    staleTime: Infinity,
  })
}

/** Who can refer for this job, and whether I can. */
export function useReferralOptions(jobId, { enabled = true } = {}) {
  return useQuery({
    queryKey: ['referrals', 'options', jobId],
    queryFn: () => getReferralOptions(jobId),
    enabled: enabled && Boolean(jobId),
  })
}
