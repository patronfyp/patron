import { Link } from 'react-router-dom'

import { personSubline, TypeChip } from '@/features/connections'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { formatJobDate } from '../lib/jobOptions'

import styles from './RecommendationCard.module.css'

/**
 * One submitted recommendation, as the company sees it (5C.1, Figma Trust
 * Badge "rec" tier, 7:184). No Figma frame for the card itself, so this
 * follows the Connection Card's shape.
 *
 * @param {{ recommendation: import('../api/jobs.api').CompanyRecommendation }} props
 */
function RecommendationCard({ recommendation }) {
  const {
    recommender,
    candidate,
    relationship,
    recommendation: text,
    submitted_at,
  } = recommendation

  return (
    <article className={styles.card}>
      <div className={styles.head}>
        <PersonAvatar person={recommender} />
        <div className={styles.who}>
          <span className={styles.name}>{recommender.full_name}</span>
          <span className={styles.subline}>{personSubline(recommender)}</span>
        </div>
        <span className={styles.badge}>Recommendation</span>
      </div>

      <div className={styles.chips}>
        <TypeChip type={relationship} />
      </div>

      <p className={styles.for}>
        Recommended{' '}
        <Link to={`/profile/${candidate.user_id}`} className={styles.candidate}>
          {candidate.full_name}
        </Link>
      </p>

      <p className={styles.text}>{text}</p>

      <p className={styles.date}>{formatJobDate(submitted_at)}</p>
    </article>
  )
}

export default RecommendationCard
