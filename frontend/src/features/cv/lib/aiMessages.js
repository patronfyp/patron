import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

/**
 * What to tell the user when an AI call fails. The limit is per hour, so it
 * never says "today"; and an unavailable AI is said plainly, since the rest of
 * the editor still works.
 *
 * @param {unknown} error
 * @param {string} fallback
 */
export function aiErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const status = error?.response?.status
  if (status === 429) return "You've reached the AI limit for now. Try again in a while."
  // The server says whether it is busy for a few seconds or not there at all.
  if (status === 503) return getApiErrorMessage(error, 'AI is unavailable right now.')
  return getApiErrorMessage(error, fallback)
}
