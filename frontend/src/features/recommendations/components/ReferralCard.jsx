import { useState } from 'react'

import { Button, Spin, Tag } from 'antd'
import { Link } from 'react-router-dom'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { useAiStatus } from '@/features/ai'
import { personSubline } from '@/features/connections'
import Icon from '@/shared/components/Icon/Icon'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useReferralOptions, useReferrerReasons } from '../hooks/useRecommendations'
import { REFERRAL } from '../lib/kinds'

import AskRecommendationModal from './AskRecommendationModal'
import RecommendSomeoneModal from './RecommendSomeoneModal'
import styles from './ReferralCard.module.css'

/**
 * "Who can refer you" on an open job (Module 6, #203): connections with a
 * verified work email at the hiring company, best fit first (Module 10.9),
 * each with "Ask". Someone who
 * works there gets "Refer someone" too. Nobody else who isn't a candidate
 * sees anything.
 *
 * @param {object} props
 * @param {{ id: string, title: string, referral_bonus?: boolean, company: { name: string } }} props.job
 * @param {boolean} props.isCandidate
 */
function ReferralCard({ job, isCandidate }) {
  const { data, isPending, isError, refetch } = useReferralOptions(job.id)
  // The AI words the reasons for the best few, only when someone is tagged.
  const { data: aiAvailable } = useAiStatus()
  const { data: aiReasons } = useReferrerReasons(job.id, {
    enabled:
      isCandidate && Boolean(aiAvailable) && Boolean(data?.referrers?.some((p) => p.best_fit)),
  })
  const [asking, setAsking] = useState(null)
  const [referring, setReferring] = useState(false)
  const company = job.company.name

  if (!isCandidate && !data?.can_refer) return null

  let body
  if (isPending) {
    body = <Spin />
  } else if (isError) {
    body = (
      <>
        <p className={styles.hint}>Couldn’t check who can refer you.</p>
        <Button size="small" onClick={() => refetch()}>
          Retry
        </Button>
      </>
    )
  } else if (!data.accepts_referrals) {
    body = <p className={styles.hint}>{company} doesn’t take employee referrals.</p>
  } else {
    body = (
      <>
        {isCandidate && data.referrers.length ? (
          <ul className={styles.list}>
            {data.referrers.map((person) => (
              <li key={person.user_id} className={styles.row}>
                <PersonAvatar person={person} />
                <span className={styles.text}>
                  <span className={styles.name}>
                    {person.full_name}
                    {person.best_fit ? (
                      <Tag color="success" className={styles.tag}>
                        Best fit
                      </Tag>
                    ) : null}
                  </span>
                  <span className={styles.subline}>{personSubline(person)}</span>
                  {aiReasons?.[person.user_id] ? (
                    <span className={styles.reasons}>
                      <Icon src={sparkleIcon} size={12} className={styles.sparkle} />
                      {aiReasons[person.user_id]}
                    </span>
                  ) : person.reasons?.length ? (
                    <span className={styles.reasons}>{person.reasons.join(' · ')}</span>
                  ) : null}
                </span>
                <Button
                  size="small"
                  onClick={() => setAsking(person)}
                  aria-label={`Ask ${person.full_name} for a referral`}
                >
                  Ask
                </Button>
              </li>
            ))}
          </ul>
        ) : null}
        {isCandidate && !data.referrers.length ? (
          <p className={styles.hint}>
            None of your connections has a verified {company} work email yet.{' '}
            <Link to="/connections" className={styles.link}>
              Find people
            </Link>
          </p>
        ) : null}
        {data.can_refer ? (
          <>
            <p className={styles.hint}>
              You have a verified {company} email, so you can refer your connections.
            </p>
            <Button onClick={() => setReferring(true)}>Refer someone</Button>
          </>
        ) : null}
      </>
    )
  }

  return (
    <section className={styles.card} aria-labelledby="referrals-title">
      <h2 className={styles.title} id="referrals-title">
        {isCandidate ? 'Who can refer you' : 'Refer to your company'}
      </h2>
      {job.referral_bonus ? <p className={styles.bonus}>This job pays a referral bonus.</p> : null}
      {body}
      {asking ? (
        <AskRecommendationModal
          open
          onClose={() => setAsking(null)}
          job={job}
          endorser={asking}
          kind={REFERRAL}
        />
      ) : null}
      {data?.can_refer ? (
        <RecommendSomeoneModal
          open={referring}
          onClose={() => setReferring(false)}
          job={job}
          kind={REFERRAL}
        />
      ) : null}
    </section>
  )
}

export default ReferralCard
