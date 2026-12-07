import { Link } from 'react-router-dom'

import { personSubline } from '@/features/connections'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { RECOMMENDATION } from '../lib/kinds'
import { forJob } from '../lib/recommendationOptions'

import styles from './RecommendationRow.module.css'
import RecommendationStatusChip from './RecommendationStatusChip'

/**
 * One recommendation, in "My recommendations": the other person, the job,
 * its status.
 *
 * @param {object} props
 * @param {import('../api/recommendations.api').Recommendation} props.recommendation
 */
function RecommendationRow({ recommendation, kind = RECOMMENDATION }) {
  const other =
    recommendation.my_side === 'candidate' ? recommendation.endorser : recommendation.candidate
  return (
    <Link to={`/${kind.path}/${recommendation.id}`} className={styles.row}>
      <PersonAvatar person={other} />
      <span className={styles.text}>
        <span className={styles.name}>{other.full_name}</span>
        <span className={styles.subline}>{personSubline(other)}</span>
        <span className={styles.job}>{forJob(recommendation.job)}</span>
        {recommendation.reference_code ? (
          <span className={styles.reference}>{recommendation.reference_code}</span>
        ) : null}
      </span>
      <RecommendationStatusChip status={recommendation.status} />
    </Link>
  )
}

export default RecommendationRow
