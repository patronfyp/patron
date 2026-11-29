import { JOB_LEVELS, JOB_TYPES, WORK_MODES } from './jobOptions'

/** The checkbox groups, in the order the Filters panel shows them (Figma 10:626). */
export const FILTER_GROUPS = [
  { key: 'work_mode', label: 'Work mode', options: WORK_MODES },
  { key: 'level', label: 'Level', options: JOB_LEVELS },
  { key: 'job_type', label: 'Job type', options: JOB_TYPES },
]

const LIST_KEYS = [...FILTER_GROUPS.map((group) => group.key), 'skills']
const TEXT_KEYS = ['q', 'location']

/** A filter that matches everything. */
export const NO_FILTERS = {
  q: '',
  location: '',
  work_mode: [],
  level: [],
  job_type: [],
  skills: [],
  salary_min: null,
}

/**
 * The filters in the address bar (`?work_mode=remote&work_mode=hybrid`), so a
 * search can be refreshed, bookmarked and shared. Unknown values are dropped.
 *
 * @param {URLSearchParams} params
 */
export function filtersFromParams(params) {
  const allowed = Object.fromEntries(
    FILTER_GROUPS.map((group) => [group.key, group.options.map((option) => option.value)]),
  )
  const filters = { ...NO_FILTERS }
  TEXT_KEYS.forEach((key) => {
    filters[key] = params.get(key) ?? ''
  })
  LIST_KEYS.forEach((key) => {
    const values = [...new Set(params.getAll(key))]
    filters[key] = allowed[key] ? values.filter((value) => allowed[key].includes(value)) : values
  })
  const salary = Number(params.get('salary_min'))
  filters.salary_min = Number.isInteger(salary) && salary > 0 ? salary : null
  return filters
}

/** The address bar for `filters` (empty ones left out), plus anything else kept. */
export function paramsFromFilters(filters, extra = {}) {
  const params = new URLSearchParams(extra)
  TEXT_KEYS.forEach((key) => {
    if (filters[key].trim()) params.set(key, filters[key])
  })
  LIST_KEYS.forEach((key) => filters[key].forEach((value) => params.append(key, value)))
  if (filters.salary_min) params.set('salary_min', String(filters.salary_min))
  return params
}

/**
 * What the API is sent: trimmed, empty ones left out, lists sorted so the
 * same filters are the same cached query whatever order they were ticked in.
 */
export function apiParams(filters) {
  const params = {}
  TEXT_KEYS.forEach((key) => {
    const value = filters[key].trim()
    if (value) params[key] = value
  })
  LIST_KEYS.forEach((key) => {
    if (filters[key].length) params[key] = [...filters[key]].sort()
  })
  if (filters.salary_min) params.salary_min = filters.salary_min
  return params
}

/**
 * The chips above the cards (Figma 10:1062), one per filter in use, each with
 * what clearing it leaves. The search box isn't one: it shows its own text.
 */
export function activeFilterChips(filters) {
  const chips = []
  FILTER_GROUPS.forEach((group) => {
    if (!filters[group.key].length) return
    const labels = group.options
      .filter((option) => filters[group.key].includes(option.value))
      .map((option) => option.label)
    chips.push({ key: group.key, label: labels.join(', '), clear: { [group.key]: [] } })
  })
  if (filters.location.trim()) {
    chips.push({ key: 'location', label: filters.location.trim(), clear: { location: '' } })
  }
  if (filters.salary_min) {
    chips.push({
      key: 'salary_min',
      label: `PKR ${Math.round(filters.salary_min / 1000)}k+`,
      clear: { salary_min: null },
    })
  }
  if (filters.skills.length) {
    chips.push({ key: 'skills', label: filters.skills.join(', '), clear: { skills: [] } })
  }
  return chips
}
