import { useState } from 'react'

import { App, Button, Input, Modal } from 'antd'
import { useNavigate } from 'react-router-dom'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useRequestRecommendation } from '../hooks/useRecommendations'
import { MAX_NOTE } from '../lib/recommendationOptions'

import styles from './AskRecommendationModal.module.css'
import ConnectionPicker from './ConnectionPicker'

/**
 * "Ask for a recommendation" (5A.1-5A.3): pick a connection, write an
 * optional note, send. Figma's own screens (12:555, 12:736, 12:1065) aren't
 * reachable from here this round, so this is one modal with three steps
 * instead of three pages.
 *
 * @param {object} props
 * @param {boolean} props.open
 * @param {() => void} props.onClose
 * @param {{ id: string, title: string }} props.job
 */
function AskRecommendationModal({ open, onClose, job }) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const requestRecommendation = useRequestRecommendation()
  const [endorser, setEndorser] = useState(null)
  const [note, setNote] = useState('')
  const [sent, setSent] = useState(false)

  const reset = () => {
    setEndorser(null)
    setNote('')
    setSent(false)
    requestRecommendation.reset()
  }

  const close = () => {
    onClose()
    reset()
  }

  const send = () => {
    requestRecommendation.mutate(
      { jobId: job.id, endorserId: endorser.user_id, note: note.trim() },
      {
        onSuccess: () => setSent(true),
        onError: (error) =>
          message.error(
            getApiErrorMessage(error, 'Could not send that request. Please try again.'),
          ),
      },
    )
  }

  const viewRequest = () => {
    close()
    navigate('/recommendations?tab=sent')
  }

  let title = 'Ask for a recommendation'
  let body
  let footer
  if (sent) {
    title = 'Request sent'
    body = (
      <p className={styles.sent}>
        {endorser.full_name} will get a notification and an email. We will let you know as soon as
        they reply.
      </p>
    )
    footer = (
      <Button type="primary" onClick={viewRequest}>
        View your requests
      </Button>
    )
  } else if (!endorser) {
    body = <ConnectionPicker onPick={setEndorser} />
    footer = null
  } else {
    body = (
      <div className={styles.note}>
        <div className={styles.picked}>
          <PersonAvatar person={endorser} />
          <span className={styles.pickedName}>{endorser.full_name}</span>
          <Button type="text" size="small" onClick={() => setEndorser(null)}>
            Change
          </Button>
        </div>
        <label className={styles.label} htmlFor="recommendation-note">
          Add a note (optional)
        </label>
        <Input.TextArea
          id="recommendation-note"
          rows={4}
          maxLength={MAX_NOTE}
          showCount
          placeholder={`Tell ${endorser.full_name.split(' ')[0]} why you'd like their recommendation.`}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
      </div>
    )
    footer = (
      <Button type="primary" loading={requestRecommendation.isPending} onClick={send}>
        Send request
      </Button>
    )
  }

  return (
    <Modal open={open} onCancel={close} title={title} footer={footer} destroyOnHidden width={480}>
      {!sent ? <p className={styles.subtitle}>For {job.title}</p> : null}
      {body}
    </Modal>
  )
}

export default AskRecommendationModal
