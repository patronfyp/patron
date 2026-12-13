import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'

import { buildCv, improveText, searchOpenJobs, tailorCv, writeCv } from '../api/ai.api'

/** `mutate({ cvId, part, text })` -> `{ text }` */
export function useImproveText() {
  return useMutation({ mutationFn: ({ cvId, ...passage }) => improveText(cvId, passage) })
}

/** `mutate({ cvId, jobId })` -> the tailoring */
export function useTailorCv() {
  return useMutation({ mutationFn: ({ cvId, jobId }) => tailorCv(cvId, jobId) })
}

/** `mutate({ cvId, answers })` -> the suggested summary, bullets and questions */
export function useWriteCv() {
  return useMutation({ mutationFn: ({ cvId, answers }) => writeCv(cvId, answers) })
}

/** `mutate({ cvId, notes })` -> jobs, projects, skills and a summary */
export function useBuildCv() {
  return useMutation({ mutationFn: ({ cvId, notes }) => buildCv(cvId, notes) })
}

/** Open jobs matching `text` (already debounced); the first ones when empty. */
export function useOpenJobs(text) {
  const q = text.trim()
  return useQuery({
    queryKey: ['cvs', 'open-jobs', q],
    queryFn: () => searchOpenJobs(q),
    staleTime: 60 * 1000,
    placeholderData: keepPreviousData,
  })
}
