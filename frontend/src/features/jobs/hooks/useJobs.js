import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  answerJobRecommendation,
  closeJob,
  createJob,
  deleteJob,
  draftJobDescription,
  getCompanyJob,
  getJobs,
  listCompanyJobs,
  listJobRecommendations,
  publishJob,
  reopenJob,
  updateJob,
} from '../api/jobs.api'

/** Every company-jobs query starts with this, so one invalidation refreshes them all. */
export const JOBS_KEY = ['companies', 'me', 'jobs']

const jobKeys = {
  list: (status) => [...JOBS_KEY, 'list', status ?? 'all'],
  detail: (id) => [...JOBS_KEY, 'detail', id],
}

/** Rows per "Load more" on the company's jobs page. */
export const JOBS_PAGE_SIZE = 20

/**
 * This company's draft jobs (#106, #107) - the onboarding Hiring step.
 *
 * @param {{ enabled?: boolean }} [options]
 */
export function useJobs({ enabled = true } = {}) {
  return useQuery({ queryKey: JOBS_KEY, queryFn: getJobs, enabled })
}

/**
 * The company's jobs a page at a time, newest first (#131).
 *
 * @param {string | undefined} status - draft / open / expired / closed, or all
 */
export function useCompanyJobs(status) {
  return useInfiniteQuery({
    queryKey: jobKeys.list(status),
    queryFn: ({ pageParam }) =>
      listCompanyJobs({ status, limit: JOBS_PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (lastPage, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
      return loaded < lastPage.total ? loaded : undefined
    },
  })
}

/** One of the company's jobs, for the edit form or the overview page. */
export function useCompanyJob(id, { enabled = true } = {}) {
  return useQuery({
    queryKey: jobKeys.detail(id),
    queryFn: () => getCompanyJob(id),
    enabled: enabled && Boolean(id),
  })
}

/** The recommendations submitted for one job, a page at a time (#147). */
export function useJobRecommendations(jobId, { enabled = true } = {}) {
  return useInfiniteQuery({
    queryKey: [...jobKeys.detail(jobId), 'recommendations'],
    queryFn: ({ pageParam }) =>
      listJobRecommendations(jobId, { limit: JOBS_PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (lastPage, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
      return loaded < lastPage.total ? loaded : undefined
    },
    enabled: enabled && Boolean(jobId),
  })
}

/** `mutate({ jobId, id, status })` - reviewed, shortlisted or rejected (#205). */
export function useAnswerJobRecommendation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: answerJobRecommendation,
    onSuccess: (_result, { jobId }) =>
      queryClient.invalidateQueries({ queryKey: [...jobKeys.detail(jobId), 'recommendations'] }),
  })
}

function useJobsWrite(mutationFn) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: JOBS_KEY }),
  })
}

export const useCreateJob = () => useJobsWrite(createJob)
export const useUpdateJob = () => useJobsWrite(updateJob)
export const useDeleteJob = () => useJobsWrite(deleteJob)
export const usePublishJob = () => useJobsWrite(publishJob)
export const useCloseJob = () => useJobsWrite(closeJob)
export const useReopenJob = () => useJobsWrite(reopenJob)

/** Drafts a description + requirements - nothing is saved (#141). */
export function useDraftJobDescription() {
  return useMutation({ mutationFn: draftJobDescription })
}
