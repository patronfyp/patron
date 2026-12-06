import { useState } from 'react'

import { Button } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import Icon from '@/shared/components/Icon/Icon'

import { useJobMatch } from '../hooks/useBoard'

import styles from './MatchInsightCard.module.css'

const UNAVAILABLE = 'AI is unavailable right now. The score above is still real.'
const LIMITED = "You've reached the AI limit for now. Try again in a while."

/**
 * The AI Insight card (Figma 7:1039): why the score is what it is, fetched
 * only on click - every call counts against the user's AI limit (#158).
 *
 * @param {{ jobId: string }} props
 */
function MatchInsightCard({ jobId }) {
  const { mutate, data, isPending, isError, error } = useJobMatch()
  const [asked, setAsked] = useState(false)

  const explain = () => {
    setAsked(true)
    mutate(jobId)
  }

  if (!asked) {
    return (
      <div className={styles.card}>
        <Button className={styles.button} onClick={explain}>
          <Icon src={sparkleIcon} size={16} />
          Explain this match
        </Button>
      </div>
    )
  }

  if (isPending) {
    return <div className={styles.card}>Working out why…</div>
  }

  if (isError) {
    const limited = error?.response?.status === 429
    return <div className={styles.card}>{limited ? LIMITED : UNAVAILABLE}</div>
  }

  return (
    <div className={styles.card}>
      {data.explanation ? (
        <>
          <p className={styles.summary}>{data.explanation.summary}</p>
          {data.explanation.strengths.length ? (
            <>
              <p className={styles.srOnly}>Strengths</p>
              <ul className={styles.list}>
                {data.explanation.strengths.map((item) => (
                  <li key={item} className={styles.strength}>
                    {item}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {data.explanation.gaps.length ? (
            <>
              <p className={styles.srOnly}>Gaps</p>
              <ul className={styles.list}>
                {data.explanation.gaps.map((item) => (
                  <li key={item} className={styles.gap}>
                    {item}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </>
      ) : (
        <p className={styles.summary}>{UNAVAILABLE}</p>
      )}

      {data.matched_skills.length ? (
        <div className={styles.skills}>
          <p className={styles.skillsLabel}>You have</p>
          <ul className={styles.skillList}>
            {data.matched_skills.map((skill) => (
              <li key={skill} className={`${styles.skill} ${styles.have}`}>
                {skill}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {data.missing_skills.length ? (
        <div className={styles.skills}>
          <p className={styles.skillsLabel}>Still missing</p>
          <ul className={styles.skillList}>
            {data.missing_skills.map((skill) => (
              <li key={skill} className={`${styles.skill} ${styles.lack}`}>
                {skill}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

export default MatchInsightCard
