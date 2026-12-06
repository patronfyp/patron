/**
 * Between a CV's content (`CvData`, as the API has it) and the editor's form.
 * The form holds the same shape; saving trims text and drops blank bullets,
 * links and skills, and keeps what the form doesn't edit (layout,
 * recommendations) as it was.
 */

const ENTRY_KEYS = ['experience', 'education', 'projects', 'certifications']

const trim = (value) => (typeof value === 'string' ? value.trim() : '')

const filled = (values = []) => values.map(trim).filter(Boolean)

function entryFrom(entry = {}) {
  return {
    title: trim(entry.title),
    organisation: trim(entry.organisation),
    location: trim(entry.location),
    start: entry.start || null,
    end: entry.current ? null : entry.end || null,
    current: Boolean(entry.current),
    bullets: filled(entry.bullets),
  }
}

/** The form's starting values for a saved CV. */
export function toFormValues(data) {
  return {
    basics: { ...data.basics, links: data.basics.links ?? [] },
    summary: data.summary,
    experience: data.experience,
    education: data.education,
    projects: data.projects,
    certifications: data.certifications,
    skills: data.skills,
    languages: data.languages,
    custom: data.custom,
    layout: data.layout,
    recommendations: data.recommendations,
  }
}

/**
 * The content to save from the form, on top of the saved content `base`.
 *
 * @param {object} values - from the form
 * @param {import('../api/cv.api').CvData} base
 * @returns {import('../api/cv.api').CvData}
 */
export function toCvData(values, base) {
  const basics = values.basics ?? {}
  const data = {
    ...base,
    basics: {
      full_name: trim(basics.full_name),
      headline: trim(basics.headline),
      city: trim(basics.city),
      email: trim(basics.email),
      phone: trim(basics.phone),
      links: filled(basics.links),
    },
    summary: trim(values.summary),
    skills: [
      ...new Map(filled(values.skills).map((skill) => [skill.toLowerCase(), skill])).values(),
    ],
    languages: (values.languages ?? [])
      .map((item) => ({ name: trim(item?.name), level: trim(item?.level) }))
      .filter((item) => item.name),
    custom: (values.custom ?? [])
      .map((item) => ({ heading: trim(item?.heading), bullets: filled(item?.bullets) }))
      .filter((item) => item.heading),
    // Which sections show and in what order, and which recommendations to show.
    layout: values.layout ?? base.layout,
    recommendations: values.recommendations ?? base.recommendations,
  }
  ENTRY_KEYS.forEach((key) => {
    data[key] = (values[key] ?? []).map(entryFrom)
  })
  return data
}

/** "2024-03" -> { year: 2024, month: 3 }; "2024" -> { year: 2024, month: null }. */
export function splitMonth(value) {
  if (!value) return { year: null, month: null }
  const [year, month] = value.split('-')
  return { year: Number(year), month: month ? Number(month) : null }
}

/** The reverse of splitMonth. No year means no date. */
export function joinMonth({ year, month }) {
  if (!year) return null
  return month ? `${year}-${String(month).padStart(2, '0')}` : String(year)
}

/** Pydantic's field errors on the content, as antd field names. */
export function fieldErrorsFrom(error) {
  const detail = error?.response?.data?.detail
  if (!Array.isArray(detail)) return []
  return detail
    .filter((item) => Array.isArray(item.loc) && item.loc[0] === 'body' && item.loc[1] === 'data')
    .map((item) => ({ name: item.loc.slice(2), errors: [item.msg] }))
    .filter((item) => item.name.length > 0)
}
