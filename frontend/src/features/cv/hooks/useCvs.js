import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { saveBlob } from '@/shared/lib/saveBlob'

import {
  createCv,
  deleteCv,
  downloadCvPdf,
  duplicateCv,
  getCv,
  listCvs,
  saveCv,
  updateCv,
} from '../api/cv.api'

/** Every CV query starts with this, so one invalidation refreshes them all. */
export const CVS_KEY = ['cvs']

const cvKeys = {
  list: () => [...CVS_KEY, 'list'],
  detail: (id) => [...CVS_KEY, 'detail', id],
}

/**
 * My CVs, without their content.
 *
 * @param {{ enabled?: boolean }} [options] - leave a list that is only needed
 *   in a dialog until the dialog is open
 */
export function useCvs({ enabled = true } = {}) {
  return useQuery({ queryKey: cvKeys.list(), queryFn: listCvs, enabled })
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

/** `mutate(id)` - makes the saved CV's PDF and hands it to the browser to save. */
export function useDownloadCvPdf() {
  return useMutation({
    mutationFn: async (id) => {
      const { blob, filename } = await downloadCvPdf(id)
      saveBlob(blob, filename)
    },
  })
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
