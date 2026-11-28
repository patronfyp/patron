import { useState } from 'react'

import { App, Modal, Select } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { usePublishJob, useReopenJob } from '../hooks/useJobs'
import { DEFAULT_OPEN_DAYS, OPEN_DAYS } from '../lib/jobOptions'

import styles from './OpenJobDialog.module.css'

const DAY_OPTIONS = OPEN_DAYS.map((days) => ({ value: days, label: `${days} days` }))

/**
 * Confirms publishing a draft, or reopening a closed or expired job, and asks
 * for how long it stays open (7-90 days, ADR 0025). A missing field comes back
 * from the backend as "To publish, add a description, a job type." and is
 * shown as is.
 *
 * @param {object} props
 * @param {import('../api/jobs.api').Job | null} props.job - the dialog is open while set
 * @param {() => void} props.onClose
 * @param {(job: import('../api/jobs.api').Job) => void} [props.onDone]
 */
function OpenJobDialog({ job, onClose, onDone }) {
  const { message } = App.useApp()
  const [openDays, setOpenDays] = useState(DEFAULT_OPEN_DAYS)
  const publish = usePublishJob()
  const reopen = useReopenJob()

  const isDraft = job?.status === 'draft'
  const mutation = isDraft ? publish : reopen

  // Each job starts from the default, not what the last one picked.
  const close = () => {
    setOpenDays(DEFAULT_OPEN_DAYS)
    onClose()
  }

  const handleOk = () => {
    mutation.mutate(
      { id: job.id, openDays },
      {
        onSuccess: (saved) => {
          message.success(isDraft ? `“${saved.title}” is live.` : `“${saved.title}” is open again.`)
          close()
          onDone?.(saved)
        },
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not open this job. Please try again.')),
      },
    )
  }

  return (
    <Modal
      open={Boolean(job)}
      title={isDraft ? 'Publish this job?' : 'Reopen this job?'}
      okText={isDraft ? 'Publish' : 'Reopen'}
      onOk={handleOk}
      onCancel={close}
      confirmLoading={mutation.isPending}
      destroyOnHidden
    >
      <p className={styles.text}>
        {isDraft
          ? `Candidates and referrers will see “${job?.title}” on the jobs board.`
          : `“${job?.title}” goes back on the jobs board.`}
      </p>
      <div className={styles.field}>
        <span id="open-days-label" className={styles.label}>
          Keep it open for
        </span>
        <Select
          value={openDays}
          onChange={setOpenDays}
          options={DAY_OPTIONS}
          aria-labelledby="open-days-label"
          className={styles.select}
        />
      </div>
      <p className={styles.hint}>After that it shows as expired, and you can reopen it.</p>
    </Modal>
  )
}

export default OpenJobDialog
