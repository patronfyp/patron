import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { createCv, deleteCv, duplicateCv, getCv, listCvs, saveCv, updateCv } from '../api/cv.api'

/** Every CV query starts with this, so one invalidation refreshes them all. */
export const CVS_KEY = ['cvs']

const cvKeys = {
  list: () => [...CVS_KEY, 'list'],
  detail: (id) => [...CVS_KEY, 'detail', id],
}

/** My CVs, without their content. */
export function useCvs() {
  return useQuery({ queryKey: cvKeys.list(), queryFn: listCvs })
}

/** One CV with its content, marks and recommendations. */
export function useCv(id) {
  return useQuery({ queryKey: cvKeys.detail(id), queryFn: () => getCv(id), enabled: Boolean(id) })
}

/** A write that leaves the saved CV in the cache and refreshes the list. */
function useCvWrite(mutationFn) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (cv) => {
      if (cv?.id) queryClient.setQueryData(cvKeys.detail(cv.id), cv)
      queryClient.invalidateQueries({ queryKey: cvKeys.list() })
    },
  })
}

export function useCreateCv() {
  return useCvWrite(createCv)
}

/** `mutate({ id, version, data })` */
export function useSaveCv() {
  return useCvWrite(saveCv)
}

/** `mutate({ id, name?, template?, is_default? })` */
export function useUpdateCv() {
  return useCvWrite(updateCv)
}

export function useDuplicateCv() {
  return useCvWrite(duplicateCv)
}

export function useDeleteCv() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteCv,
    onSuccess: (_result, id) => {
      queryClient.removeQueries({ queryKey: cvKeys.detail(id) })
      queryClient.invalidateQueries({ queryKey: cvKeys.list() })
    },
  })
}
