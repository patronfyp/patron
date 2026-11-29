// WorkMode in backend/app/modules/profiles/models.py - jobs reuse it.
export const WORK_MODES = [
  { value: 'on_site', label: 'On-site' },
  { value: 'hybrid', label: 'Hybrid' },
  { value: 'remote', label: 'Remote' },
]

const WORK_MODE_LABELS = Object.fromEntries(WORK_MODES.map((mode) => [mode.value, mode.label]))

// Company.hiring_timeline in backend/app/modules/companies/models.py.
export const HIRING_TIMELINES = [
  { value: 'this_month', label: 'This month' },
  { value: 'this_quarter', label: 'This quarter' },
  { value: 'always', label: 'Always hiring' },
]

/** "Lahore · Hybrid · PKR 450k-600k" (Figma 67:1170) - only the parts that exist. */
export function jobSummary(job) {
  const salary =
    job.salary_min !== null &&
    job.salary_min !== undefined &&
    job.salary_max !== null &&
    job.salary_max !== undefined
      ? `PKR ${Math.round(job.salary_min / 1000)}k–${Math.round(job.salary_max / 1000)}k`
      : null
  return [job.location, WORK_MODE_LABELS[job.work_mode], salary].filter(Boolean).join(' · ')
}

// JobType and JobLevel in backend/app/modules/jobs/models.py.
export const JOB_TYPES = [
  { value: 'full_time', label: 'Full-time' },
  { value: 'part_time', label: 'Part-time' },
  { value: 'contract', label: 'Contract' },
  { value: 'internship', label: 'Internship' },
]

export const JOB_LEVELS = [
  { value: 'intern', label: 'Intern' },
  { value: 'junior', label: 'Junior' },
  { value: 'mid', label: 'Mid-level' },
  { value: 'senior', label: 'Senior' },
  { value: 'lead', label: 'Lead' },
]

/**
 * The status a job shows (ADR 0025) and its chip (Figma Chip/*, 15:329):
 * open is the accent, expired a warning, a draft the AI blue, closed neutral.
 */
export const JOB_STATUSES = [
  { value: 'draft', label: 'Draft', tone: 'ai' },
  { value: 'open', label: 'Open', tone: 'accent' },
  { value: 'expired', label: 'Expired', tone: 'warning' },
  { value: 'closed', label: 'Closed', tone: 'neutral' },
]

// The backend's publish rules (backend/app/modules/jobs/schemas.py).
export const MIN_DESCRIPTION = 50
export const OPEN_DAYS = [7, 14, 30, 60, 90]
export const DEFAULT_OPEN_DAYS = 30

const JOB_TYPE_LABELS = Object.fromEntries(JOB_TYPES.map((type) => [type.value, type.label]))
const JOB_LEVEL_LABELS = Object.fromEntries(JOB_LEVELS.map((level) => [level.value, level.label]))

/** "Mid-level · Full-time" - only the parts that are set. */
export function jobKind(job) {
  return [JOB_LEVEL_LABELS[job.level], JOB_TYPE_LABELS[job.job_type]].filter(Boolean).join(' · ')
}

/** "28 Nov 2026", or null. */
export function formatJobDate(isoTime) {
  if (!isoTime) return null
  return new Date(isoTime).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

const thousands = (amount) => `${Math.round(amount / 1000)}k`

/** "PKR 450–600k", "From PKR 450k", "Up to PKR 600k", or null (Figma 7:674). */
export function salaryText(job) {
  const min = job.salary_min ?? null
  const max = job.salary_max ?? null
  if (min !== null && max !== null) return `PKR ${Math.round(min / 1000)}–${thousands(max)}`
  if (min !== null) return `From PKR ${thousands(min)}`
  if (max !== null) return `Up to PKR ${thousands(max)}`
  return null
}

export const workModeLabel = (value) => WORK_MODE_LABELS[value] ?? null
export const jobTypeLabel = (value) => JOB_TYPE_LABELS[value] ?? null
export const jobLevelLabel = (value) => JOB_LEVEL_LABELS[value] ?? null

/** "Posted today", "Posted 3 days ago", "Posted 28 Nov 2026". */
export function postedText(isoTime, now = new Date()) {
  if (!isoTime) return null
  const days = Math.floor((now - new Date(isoTime)) / 86_400_000)
  if (days <= 0) return 'Posted today'
  if (days === 1) return 'Posted yesterday'
  if (days < 30) return `Posted ${days} days ago`
  return `Posted ${formatJobDate(isoTime)}`
}
