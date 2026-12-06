import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { suggestSkills } from '../api/skills.api'

/** Suggestions start once this many characters are typed: one letter matches too much to help. */
export const MIN_SEARCH_LENGTH = 2

/**
 * Skills that start with `text`. Nothing is asked until enough is typed; the
 * last answer stays on screen while the next one loads, so the list doesn't blink.
 *
 * @param {string} text - already debounced
 */
export function useSkillSuggestions(text) {
  const q = text.trim().toLowerCase()
  return useQuery({
    queryKey: ['skills', 'suggest', q],
    queryFn: () => suggestSkills(q),
    enabled: q.length >= MIN_SEARCH_LENGTH,
    staleTime: 5 * 60 * 1000,
    placeholderData: keepPreviousData,
  })
}
