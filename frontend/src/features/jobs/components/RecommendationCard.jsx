import { App, Button } from 'antd'
import { Link } from 'react-router-dom'

import { personSubline, TypeChip } from '@/features/connections'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useAnswerJobRecommendation } from '../hooks/useJobs'
import { formatJobDate } from '../lib/jobOptions'

import styles from './RecommendationCard.module.css'

const COMPANY_STATUS = {
  reviewed: { label: 'Reviewed', tone: 'neutral' },
  shortlisted: { label: 'Shortlisted', tone: 'success' },
  rejected: { label: 'Rejected', tone: 'danger' },
}

/**
 * One submitted recommendation or referral, as the company sees it (5C.1,
 * #205, Figma Trust Badge "rec"/"emp" tiers, 7:184). No Figma frame for the
 * card itself, so this follows the Connection Card's shape.
 *
 * @param {object} props
 * @param {import('../api/jobs.api').CompanyRecommendation} props.recommendation
 * @param {string} props.jobId
 * @param {boolean} props.canEdit - owners and recruiters answer; interviewers only read
 */
function RecommendationCard({ recommendation, jobId, canEdit }) {
  const { message } = App.useApp()
  const answer = useAnswerJobRecommendation()
  const {
    id,
    recommender,
    candidate,
    relationship,
    recommendation: text,
    submitted_at,
    type,
    reference_code,
    bonus_eligible,
    company_status,
  } = recommendation
  const isReferral = type === 'employee_referral'

  const respond = (status) =>
    answer.mutate(
      { jobId, id, status },
      {
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not save that. Please try again.')),
      },
    )

  return (
    <article className={styles.card}>
      <div className={styles.head}>
        <PersonAvatar person={recommender} />
        <div className={styles.who}>
          <span className={styles.name}>{recommender.full_name}</span>
          <span className={styles.subline}>{personSubline(recommender)}</span>
        </div>
        <span className={styles.badge}>{isReferral ? 'Referral' : 'Recommendation'}</span>
      </div>

      <div className={styles.chips}>
        <TypeChip type={relationship} />
        {isReferral ? <span className={styles.empBadge}>Verified employee</span> : null}
        {bonus_eligible ? <span className={styles.bonus}>Bonus eligible</span> : null}
      </div>

      <p className={styles.for}>
        {isReferral ? 'Referred' : 'Recommended'}{' '}
        <Link to={`/profile/${candidate.user_id}`} className={styles.candidate}>
          {candidate.full_name}
        </Link>
      </p>

      <p className={styles.text}>{text}</p>

      <div className={styles.foot}>
        <p className={styles.date}>{formatJobDate(submitted_at)}</p>
        {reference_code ? <p className={styles.reference}>{reference_code}</p> : null}
      </div>

      {company_status ? (
        <span className={`${styles.statusChip} ${styles[COMPANY_STATUS[company_status].tone]}`}>
          {COMPANY_STATUS[company_status].label}
        </span>
      ) : null}

      {canEdit ? (
        <div className={styles.actions}>
          <Button
            size="small"
            type={company_status === 'reviewed' ? 'primary' : 'default'}
            loading={answer.isPending && answer.variables?.status === 'reviewed'}
            onClick={() => respond('reviewed')}
          >
            Reviewed
          </Button>
          <Button
            size="small"
            type={company_status === 'shortlisted' ? 'primary' : 'default'}
            loading={answer.isPending && answer.variables?.status === 'shortlisted'}
            onClick={() => respond('shortlisted')}
          >
            Shortlist
          </Button>
          <Button
            size="small"
            danger
            type={company_status === 'rejected' ? 'primary' : 'default'}
            loading={answer.isPending && answer.variables?.status === 'rejected'}
            onClick={() => respond('rejected')}
          >
            Reject
          </Button>
        </div>
      ) : null}
    </article>
  )
}

export default RecommendationCard
