import { STATUS_META } from '../lib/recommendationOptions'

import styles from './RecommendationStatusChip.module.css'

/** Waiting / Submitted / Declined / Withdrawn / Expired, as a Figma Chip. */
function RecommendationStatusChip({ status }) {
  const { label, tone } = STATUS_META[status] ?? STATUS_META.requested
  return <span className={`${styles.chip} ${styles[tone]}`}>{label}</span>
}

export default RecommendationStatusChip
