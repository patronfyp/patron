import { Button, Progress } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useAtsReport } from '../hooks/useAtsReport'

import styles from './AtsReport.module.css'

// From here up the CV reads well to a hiring system; below the second mark it needs work.
const GOOD = 80
const FAIR = 60

function verdict(score) {
  if (score >= GOOD) return { text: 'Reads well', tone: 'good' }
  if (score >= FAIR) return { text: 'Could be better', tone: 'fair' }
  return { text: 'Needs work', tone: 'low' }
}

function Rule({ check }) {
  const full = check.points === check.max_points
  return (
    <li className={styles.rule}>
      <span className={styles.row}>
        <span>{check.label}</span>
        <span className={full ? styles.full : styles.short}>
          {check.points}/{check.max_points}
        </span>
      </span>
      {check.tip ? <span className={styles.tip}>{check.tip}</span> : null}
    </li>
  )
}

/**
 * How a hiring system reads this CV: a score from fixed rules (no AI), what each
 * rule earned and how to get the rest. It is about the saved CV, and follows
 * each save.
 *
 * @param {object} props
 * @param {string} props.cvId
 * @param {number} props.version - of the saved content
 * @param {string} props.template
 */
function AtsReport({ cvId, version, template }) {
  const { data, error, isError, isFetching, refetch } = useAtsReport(cvId, version, template)

  if (isError) {
    return (
      <div className={styles.report}>
        <p className={styles.note}>
          {getApiErrorMessage(error, 'Could not check this CV just now.')}
        </p>
        <Button size="small" onClick={() => refetch()}>
          Try again
        </Button>
      </div>
    )
  }

  if (!data?.checks) return <p className={styles.note}>Checking your CV…</p>

  const { text, tone } = verdict(data.score)
  return (
    <div className={styles.report} aria-busy={isFetching}>
      <div className={styles.summary}>
        <p className={styles.score}>
          {data.score}
          <span className={styles.outOf}>/100</span>
        </p>
        <p className={`${styles.verdict} ${styles[tone]}`}>{text}</p>
        <p className={styles.note}>
          {data.pages} {data.pages === 1 ? 'page' : 'pages'} · {data.words} words
          {isFetching ? ' · updating…' : ''}
        </p>
      </div>
      <Progress percent={data.score} showInfo={false} size="small" />
      <ul className={styles.rules}>
        {data.checks.map((check) => (
          <Rule key={check.label} check={check} />
        ))}
      </ul>
      <p className={styles.note}>
        Checked on what your CV says and how long its PDF is. These rules are our own guide to what
        hiring systems and recruiters read well, not a published standard.
      </p>
    </div>
  )
}

export default AtsReport
