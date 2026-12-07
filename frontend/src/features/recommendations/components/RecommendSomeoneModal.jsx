import { useState } from 'react'

import { App, Button, Input, Modal } from 'antd'
import { useNavigate } from 'react-router-dom'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useRecommendSomeone } from '../hooks/useRecommendations'
import { RECOMMENDATION } from '../lib/kinds'
import { MAX_RECOMMENDATION, MIN_RECOMMENDATION } from '../lib/recommendationOptions'

import ConnectionPicker from './ConnectionPicker'
import JobPicker from './JobPicker'
import styles from './RecommendSomeoneModal.module.css'

/**
 * "Recommend someone" (5B.1-5B.3): from a job, pick a connection; from a
 * profile, pick an open job. Either way, write the recommendation up front
 * and send it - it waits for the candidate's consent before reaching the
 * company (5B.4). One modal with three steps, as the Ask flow's.
 *
 * @param {object} props
 * @param {boolean} props.open
 * @param {() => void} props.onClose
 * @param {{ id: string, title: string }} [props.job] - fixed, from Job Detail
 * @param {{ user_id: string, full_name: string }} [props.candidate] - fixed, from a profile
 */
function RecommendSomeoneModal({
  open,
  onClose,
  job: fixedJob,
  candidate: fixedCandidate,
  kind = RECOMMENDATION,
}) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const recommendSomeone = useRecommendSomeone(kind)
  const [job, setJob] = useState(fixedJob ?? null)
  const [candidate, setCandidate] = useState(fixedCandidate ?? null)
  const [text, setText] = useState('')
  const [sent, setSent] = useState(false)

  const tooShort = text.trim().length > 0 && text.trim().length < MIN_RECOMMENDATION

  const reset = () => {
    setJob(fixedJob ?? null)
    setCandidate(fixedCandidate ?? null)
    setText('')
    setSent(false)
    recommendSomeone.reset()
  }

  const close = () => {
    onClose()
    reset()
  }

  const send = () => {
    recommendSomeone.mutate(
      { jobId: job.id, candidateId: candidate.user_id, recommendation: text.trim() },
      {
        onSuccess: () => setSent(true),
        onError: (error) =>
          message.error(
            getApiErrorMessage(error, `Could not send that ${kind.noun}. Please try again.`),
          ),
      },
    )
  }

  const viewRequest = () => {
    const to = kind.offeredLink(recommendSomeone.data?.id)
    close()
    navigate(to)
  }

  let title = kind.offerTitle
  let body
  let footer
  if (sent) {
    title = 'Sent for their consent'
    body = (
      <p className={styles.sent}>
        {candidate.full_name} will get a notification and an email. It only reaches the company once
        they agree.
      </p>
    )
    footer = (
      <Button type="primary" onClick={viewRequest}>
        {kind.viewOffered}
      </Button>
    )
  } else if (!candidate) {
    body = <ConnectionPicker onPick={setCandidate} />
    footer = null
  } else if (!job) {
    body = <JobPicker onPick={setJob} />
    footer = null
  } else {
    body = (
      <div className={styles.note}>
        <div className={styles.picked}>
          <PersonAvatar person={candidate} />
          <span className={styles.pickedName}>{candidate.full_name}</span>
          {fixedCandidate ? null : (
            <Button type="text" size="small" onClick={() => setCandidate(null)}>
              Change
            </Button>
          )}
        </div>
        <label className={styles.label} htmlFor="recommendation-text">
          Write your {kind.noun}
        </label>
        <Input.TextArea
          id="recommendation-text"
          rows={6}
          maxLength={MAX_RECOMMENDATION}
          showCount
          placeholder={`What makes ${candidate.full_name.split(' ')[0]} a good fit for this role?`}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        {tooShort ? (
          <p className={styles.error} role="alert">
            Write at least {MIN_RECOMMENDATION} characters to send.
          </p>
        ) : null}
      </div>
    )
    footer = (
      <Button
        type="primary"
        loading={recommendSomeone.isPending}
        disabled={text.trim().length < MIN_RECOMMENDATION}
        onClick={send}
      >
        Send for consent
      </Button>
    )
  }

  return (
    <Modal open={open} onCancel={close} title={title} footer={footer} destroyOnHidden width={480}>
      {!sent && job ? <p className={styles.subtitle}>For {job.title}</p> : null}
      {body}
    </Modal>
  )
}

export default RecommendSomeoneModal
