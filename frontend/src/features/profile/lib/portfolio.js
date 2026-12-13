import { safeWebUrl, shortUniversity } from './profileView'

const MONTH = new Intl.DateTimeFormat('en-GB', { month: 'short', year: 'numeric' })

/** "2025-06" -> "Jun 2025"; a bare year stays a year. */
export function monthLabel(value) {
  if (!value) return ''
  const [year, month] = value.split('-')
  return month ? MONTH.format(new Date(Number(year), Number(month) - 1)) : year
}

/** "Jun 2025 – Aug 2025", "2023 – Present", or "" without dates. */
export function period({ start, end, current } = {}) {
  const dates = [monthLabel(start), current ? 'Present' : monthLabel(end)].filter(Boolean)
  return [...new Set(dates)].join(' – ')
}

const plain = (text) => (text ?? '').trim().toLowerCase()

/** The CV entry about the same place as `name`, if there is one. */
export function matchingEntry(entries, name) {
  const wanted = [plain(name), plain(shortUniversity(name))].filter(Boolean)
  return entries.find((entry) => wanted.includes(plain(entry.organisation)))
}

/** The LinkedIn, GitHub and portfolio addresses that are safe to link to. */
export function profileLinks(profile) {
  return [
    ['linkedin', 'LinkedIn', profile.linkedin_url],
    ['github', 'GitHub', profile.github_url],
    ['portfolio', 'Portfolio', profile.portfolio_url],
  ]
    .map(([key, label, value]) => ({ key, label, url: safeWebUrl(value) }))
    .filter((link) => link.url)
}

/**
 * The checks behind the trust score: each is a fact the platform holds, and
 * the score is simply the share of them that are met. Nothing is stored.
 */
export function trustChecks(profile, trust) {
  return [
    {
      label: 'Verified education or employer',
      met: Boolean(profile.university_verified || profile.employer_verified),
    },
    { label: 'LinkedIn profile added', met: Boolean(safeWebUrl(profile.linkedin_url)) },
    {
      label: 'GitHub or portfolio added',
      met: Boolean(safeWebUrl(profile.github_url) || safeWebUrl(profile.portfolio_url)),
    },
    { label: 'Recommendation received', met: (trust?.recommendations ?? 0) > 0 },
    { label: 'Referral received', met: (trust?.referrals ?? 0) > 0 },
  ]
}

export function scrollToSection(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
