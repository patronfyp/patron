import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  getBoardJob,
  getJobMatch,
  listSavedJobs,
  saveJob,
  searchJobs,
  unsaveJob,
} from '../api/board.api'

/** Every jobs-board query starts with this. */
export const BOARD_KEY = ['jobs']

export const boardKeys = {
  search: (filters) => [...BOARD_KEY, 'search', filters],
  saved: () => [...BOARD_KEY, 'saved'],
  recommended: (limit) => [...BOARD_KEY, 'recommended', limit],
  detail: (id) => [...BOARD_KEY, 'detail', id],
}

/** Cards per "Load more": rows of two, as Figma lays them out. */
export const BOARD_PAGE_SIZE = 20

const nextOffset = (lastPage, pages) => {
  const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
  return loaded < lastPage.total ? loaded : undefined
}

/**
 * Open jobs matching `filters`, a page at a time (#132).
 *
 * @param {object} filters - the search params, already cleaned (see lib/boardFilters)
 */
export function useJobSearch(filters) {
  return useInfiniteQuery({
    queryKey: boardKeys.search(filters),
    queryFn: ({ pageParam }) =>
      searchJobs({ ...filters, limit: BOARD_PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  })
}

/**
 * The jobs that fit me best, the first few only: those listing a skill on my
 * profile, best match first (Module 10.7). Empty for a profile with no skills.
 *
 * @param {number} limit
 */
export function useRecommendedJobs(limit = 4) {
  return useQuery({
    queryKey: boardKeys.recommended(limit),
    queryFn: () => searchJobs({ for_you: true, limit }),
  })
}

/** My saved jobs, a page at a time. */
export function useSavedJobs() {
  return useInfiniteQuery({
    queryKey: boardKeys.saved(),
    queryFn: ({ pageParam }) => listSavedJobs({ limit: BOARD_PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  })
}

/** One job with its full posting. */
export function useBoardJob(id) {
  return useQuery({ queryKey: boardKeys.detail(id), queryFn: () => getBoardJob(id) })
}

/**
 * The match explanation, fetched only when asked for (#158) - every call
 * counts against the AI limit, so this is a mutation, not a query.
 *
 * `mutate(jobId)`
 */
export function useJobMatch() {
  return useMutation({ mutationFn: getJobMatch })
}

/** `job` with `saved` set, wherever it appears in a cached page or detail. */
function markSaved(data, id, saved) {
  if (!data) return data
  if (data.items) {
    return {
      ...data,
      items: data.items.map((item) => (item.id === id ? { ...item, saved } : item)),
    }
  }
  if (data.pages) {
    return {
      ...data,
      pages: data.pages.map((page) => ({
        ...page,
        items: page.items.map((item) => (item.id === id ? { ...item, saved } : item)),
      })),
    }
  }
  return data.id === id ? { ...data, saved } : data
}

/**
 * Save or unsave a job. The bookmark flips at once in every list and the
 * detail (optimistic), and flips back if the server refuses.
 */
export function useToggleSaved() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, saved }) => (saved ? saveJob(id) : unsaveJob(id)),
    onMutate: async ({ id, saved }) => {
      await queryClient.cancelQueries({ queryKey: BOARD_KEY })
      const before = queryClient.getQueriesData({ queryKey: BOARD_KEY })
      queryClient.setQueriesData({ queryKey: BOARD_KEY }, (data) => markSaved(data, id, saved))
      return { before }
    },
    onError: (_error, _variables, context) => {
      context?.before.forEach(([key, data]) => queryClient.setQueryData(key, data))
    },
    // The saved list gains or loses a job; refetch it rather than guess its order.
    onSettled: () => queryClient.invalidateQueries({ queryKey: boardKeys.saved() }),
  })
}
