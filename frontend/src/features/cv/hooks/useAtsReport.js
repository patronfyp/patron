import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { getCvAtsReport } from '../api/ats.api'

import { CVS_KEY } from './useCvs'

/**
 * The ATS report of one saved CV. Keyed by what changes the PDF - the content
 * version and the template - so it is asked for again after each save, and the
 * last report stays on screen meanwhile.
 */
export function useAtsReport(id, version, template) {
  return useQuery({
    queryKey: [...CVS_KEY, 'ats', id, version, template],
    queryFn: () => getCvAtsReport(id),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  })
}
