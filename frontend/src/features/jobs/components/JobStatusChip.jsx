import { JOB_STATUSES } from '../lib/jobOptions'

import styles from './JobStatusChip.module.css'

const BY_VALUE = Object.fromEntries(JOB_STATUSES.map((status) => [status.value, status]))

/**
 * Draft / Open / Expired / Closed, as a Figma Chip (24px, radius 6, 15:329).
 *
 * @param {{ status: 'draft' | 'open' | 'expired' | 'closed' }} props
 */
function JobStatusChip({ status }) {
  const { label, tone } = BY_VALUE[status] ?? BY_VALUE.draft
  return <span className={`${styles.chip} ${styles[tone]}`}>{label}</span>
}

export default JobStatusChip
