import { useState } from 'react'

import { useMutation } from '@tanstack/react-query'
import { App, Button } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import { estimateSalary } from '../api/salary.api'

import styles from './SalaryGuide.module.css'

const range = ({ low, high }) =>
  `PKR ${low.toLocaleString('en-US')} – ${high.toLocaleString('en-US')} a month`

/**
 * What this job pays in this city, to help fill a salary field. Asked for, not
 * automatic: it is an AI call. The market figure is the AI's estimate and says
 * so; our own open jobs are shown beside it when there are enough.
 *
 * @param {object} props
 * @param {string} [props.title]
 * @param {string} [props.location]
 * @param {string} [props.level]
 * @param {string} [props.jobType]
 * @param {string} [props.workMode]
 * @param {string[]} [props.skills]
 * @param {(range: { low: number, high: number }) => void} props.onUse
 */
function SalaryGuide({ title, location, level, jobType, workMode, skills, onUse }) {
  const { message } = App.useApp()
  const estimate = useMutation({ mutationFn: estimateSalary })
  // Which job the figures on screen are for: change it and they are stale.
  const job = {
    title: title?.trim() ?? '',
    location: location?.trim() || undefined,
    level,
    job_type: jobType,
    work_mode: workMode,
    skills: skills ?? [],
  }
  const key = JSON.stringify(job)
  const [askedFor, setAskedFor] = useState(null)
  const data = askedFor === key ? estimate.data : null

  const run = () => {
    setAskedFor(key)
    estimate.mutate(job, {
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not estimate the salary just now.')),
    })
  }

  return (
    <div className={styles.guide} aria-live="polite">
      <Button
        className={styles.run}
        icon={<Icon src={sparkleIcon} size={14} />}
        disabled={!job.title}
        loading={estimate.isPending}
        onClick={run}
      >
        Estimate market salary
      </Button>
      {!job.title ? <p className={styles.note}>Add the job title first.</p> : null}

      {data ? (
        <>
          {data.market ? (
            <div className={styles.result}>
              <p className={styles.figure}>{range(data.market)}</p>
              <p className={styles.note}>
                AI estimate for {job.location ?? 'Pakistan'}, not live market data: check before you
                use it. {data.market.note}
              </p>
              <Button size="small" onClick={() => onUse(data.market)}>
                Use this range
              </Button>
            </div>
          ) : (
            <p className={styles.note}>The AI could not estimate this just now.</p>
          )}
          {data.ours.low && data.ours.high ? (
            <p className={styles.note}>
              For comparison, {data.ours.count} open jobs like this on Patron pay {range(data.ours)}
              {data.ours.same_level ? '' : ' (all levels)'}.
            </p>
          ) : null}
        </>
      ) : null}
    </div>
  )
}

export default SalaryGuide
