import { useState } from 'react'

import { App, Button, Input, Modal, Select } from 'antd'
import { useNavigate } from 'react-router-dom'

import { useAiStatus } from '@/features/ai'
import { useCvs } from '@/features/cv'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useDraftRequestNote, useRequestRecommendation } from '../hooks/useRecommendations'
import { RECOMMENDATION } from '../lib/kinds'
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
 * @param {{ user_id: string, full_name: string }} [props.endorser] - already
 *   chosen, e.g. from "Who can refer you": no picking step
 * @param {typeof RECOMMENDATION} [props.kind]
 */
function AskRecommendationModal({
  open,
  onClose,
  job,
  endorser: fixedEndorser,
  kind = RECOMMENDATION,
}) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const requestRecommendation = useRequestRecommendation(kind)
  const draftNote = useDraftRequestNote(kind)
  const { data: aiAvailable } = useAiStatus()
  const [picked, setEndorser] = useState(null)
  const endorser = fixedEndorser ?? picked
  const [note, setNote] = useState('')
  const [sent, setSent] = useState(false)
  // Which CV they can read: untouched (the default CV, if I have one), my
  // uploaded one ('uploaded'), or the id of a CV Builder CV.
  const [cvChoice, setCvChoice] = useState(undefined)
  // Only asked for once there is someone to ask: not on every job page.
  const { data: cvs } = useCvs({ enabled: open && Boolean(endorser) })
  const defaultCv = cvs?.find((cv) => cv.is_default)?.id ?? 'uploaded'
  const chosenCv = cvChoice ?? defaultCv

  const reset = () => {
    setEndorser(null)
    setNote('')
    setCvChoice(undefined)
    setSent(false)
    requestRecommendation.reset()
  }

  const close = () => {
    onClose()
    reset()
  }

  const send = () => {
    requestRecommendation.mutate(
      {
        jobId: job.id,
        endorserId: endorser.user_id,
        note: note.trim(),
        cvId: cvs?.length && chosenCv !== 'uploaded' ? chosenCv : undefined,
      },
      {
        onSuccess: () => setSent(true),
        onError: (error) =>
          message.error(
            getApiErrorMessage(error, 'Could not send that request. Please try again.'),
          ),
      },
    )
  }

  const writeNote = () =>
    draftNote.mutate(
      { jobId: job.id, endorserId: endorser.user_id },
      {
        onSuccess: ({ note: written }) => setNote(written),
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not write a note just now.')),
      },
    )

  const viewRequest = () => {
    const to = kind.sentLink(requestRecommendation.data?.id)
    close()
    navigate(to)
  }

  let title = kind.askTitle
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
        {kind.viewSent}
      </Button>
    )
  } else if (!endorser) {
    body = <ConnectionPicker onPick={setEndorser} jobId={job.id} />
    footer = null
  } else {
    body = (
      <div className={styles.note}>
        <div className={styles.picked}>
          <PersonAvatar person={endorser} />
          <span className={styles.pickedName}>{endorser.full_name}</span>
          {fixedEndorser ? null : (
            <Button type="text" size="small" onClick={() => setEndorser(null)}>
              Change
            </Button>
          )}
        </div>
        <div className={styles.noteHead}>
          <label className={styles.label} htmlFor="recommendation-note">
            Add a note (optional)
          </label>
          {aiAvailable ? (
            <Button size="small" loading={draftNote.isPending} onClick={writeNote}>
              Write it with AI
            </Button>
          ) : null}
        </div>
        <Input.TextArea
          id="recommendation-note"
          rows={4}
          maxLength={MAX_NOTE}
          showCount
          placeholder={`Tell ${endorser.full_name.split(' ')[0]} why you'd like their ${kind.noun}.`}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
        {cvs?.length ? (
          <>
            <label className={`${styles.label} ${styles.cvLabel}`} htmlFor="recommendation-cv">
              The CV they can read
            </label>
            <Select
              id="recommendation-cv"
              value={chosenCv}
              onChange={setCvChoice}
              options={[
                ...cvs.map((cv) => ({
                  value: cv.id,
                  label: cv.is_default ? `${cv.name} (default)` : cv.name,
                })),
                { value: 'uploaded', label: 'My uploaded CV, if I have one' },
              ]}
            />
            <p className={styles.hint}>They can read it only while they decide on your request.</p>
          </>
        ) : null}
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
