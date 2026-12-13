import { CV_LIMITS } from './cvLimits'

const same = (a, b) => (a ?? '').trim().toLowerCase() === (b ?? '').trim().toLowerCase()
const bare = (entry) => !(entry?.bullets ?? []).some((line) => line?.trim())

/**
 * Adds the drafted jobs or projects to the ones in the CV. A bare entry the CV
 * started with (from the profile, no bullets yet) for the same place is replaced
 * by the drafted one; everything the person wrote stays.
 *
 * @param {object[]} current - the entries in the form
 * @param {object[]} built - the drafted entries
 * @param {number} [max]
 */
export function mergeEntries(current = [], built = [], max = CV_LIMITS.entries) {
  const key = (entry) => entry.organisation || entry.title
  const kept = current.filter(
    (entry) => !(bare(entry) && built.some((next) => same(key(next), key(entry)))),
  )
  return [...kept, ...built].slice(0, max)
}

/** The drafted skills added to the CV's own, each once. */
export function mergeSkills(current = [], built = [], max = CV_LIMITS.skills) {
  const have = new Set(current.map((skill) => skill.toLowerCase()))
  return [...current, ...built.filter((skill) => !have.has(skill.toLowerCase()))].slice(0, max)
}
