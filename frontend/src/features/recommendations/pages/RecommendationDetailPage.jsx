import { useState } from 'react'

import { Alert, App, Button, Flex, Input, Spin, Tooltip } from 'antd'
import { Link, useNavigate, useParams } from 'react-router-dom'

import fileIcon from '@/assets/icons/file-18b.svg'
import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { useAiStatus } from '@/features/ai'
import { personSubline } from '@/features/connections'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'
import { saveBlob } from '@/shared/lib/saveBlob'

import { downloadCandidateCv } from '../api/recommendations.api'
import RecommendationStatusChip from '../components/RecommendationStatusChip'
import {
  useAcceptRecommendation,
  useDeclineRecommendation,
  useDraftRecommendation,
  useRecommendation,
  useSubmitRecommendation,
  useWithdrawRecommendation,
} from '../hooks/useRecommendations'
import { RECOMMENDATION } from '../lib/kinds'
import {
  COMPANY_ANSWERS,
  MAX_DECLINE_REASON,
  MAX_RECOMMENDATION,
  MIN_RECOMMENDATION,
  forJob,
} from '../lib/recommendationOptions'

import styles from './RecommendationDetailPage.module.css'

/** Saves the browser's downloaded CV under its real filename. */
async function saveCv(id, kind, message) {
  try {
    const { blob, filename } = await downloadCandidateCv(id, kind)
    saveBlob(blob, filename)
  } catch (error) {
    message.error(getApiErrorMessage(error, 'Could not download the CV.'))
  }
}

/**
 * "Draft with AI" (#146): fills the text box from the candidate's profile and
 * the job's requirements. The endorser edits before submitting - nothing
 * here is submitted.
 */
function DraftWithAiButton({ recommendationId, kind, hasText, onDraft }) {
  const { message, modal } = App.useApp()
  const { data: aiAvailable, isPending: isStatusPending } = useAiStatus()
  const draft = useDraftRecommendation(kind)

  const run = () => {
    draft.mutate(recommendationId, {
      onSuccess: ({ recommendation }) => onDraft(recommendation),
      onError: (error) => message.error(getApiErrorMessage(error, 'AI is unavailable right now.')),
    })
  }

  const write = () => {
    if (hasText) {
      modal.confirm({
        title: 'Replace what you’ve written?',
        content: 'The AI draft replaces the text below.',
        okText: 'Replace',
        onOk: run,
      })
      return
    }
    run()
  }

  const disabled = isStatusPending || !aiAvailable
  const button = (
    <Button
      className={styles.aiButton}
      icon={<Icon src={sparkleIcon} size={16} />}
      loading={draft.isPending}
      disabled={disabled}
      onClick={write}
    >
      Draft with AI
    </Button>
  )
  if (disabled && !draft.isPending) {
    return (
      <Tooltip title="AI is unavailable right now.">
        {/* A disabled button swallows pointer events, so the tooltip needs a wrapper. */}
        <span>{button}</span>
      </Tooltip>
    )
  }
  return button
}

/** The endorser's form, while the request still waits for an answer (5A.4-5A.6). */
function ReviewForm({ recommendation, kind }) {
  const { message } = App.useApp()
  const submit = useSubmitRecommendation(kind)
  const decline = useDeclineRecommendation(kind)
  const [text, setText] = useState('')
  const [declining, setDeclining] = useState(false)
  const [reason, setReason] = useState('')

  const tooShort = text.trim().length > 0 && text.trim().length < MIN_RECOMMENDATION

  const onSubmit = () => {
    submit.mutate(
      { id: recommendation.id, recommendation: text.trim() },
      {
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not submit that. Please try again.')),
      },
    )
  }

  const onDecline = () => {
    decline.mutate(
      { id: recommendation.id, reason: reason.trim() },
      {
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not decline. Please try again.')),
      },
    )
  }

  return (
    <div className={styles.card}>
      <div className={styles.cardHeading}>
        <h2 className={styles.cardTitle}>Write your {kind.noun}</h2>
        {declining ? null : (
          <DraftWithAiButton
            recommendationId={recommendation.id}
            kind={kind}
            hasText={text.trim().length > 0}
            onDraft={setText}
          />
        )}
      </div>
      <p className={styles.hint}>
        At least {MIN_RECOMMENDATION} characters. The candidate will see exactly what you write.
      </p>
      <Input.TextArea
        rows={6}
        maxLength={MAX_RECOMMENDATION}
        showCount
        placeholder={`What makes ${recommendation.candidate.full_name.split(' ')[0]} a good fit for this role?`}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      {tooShort ? (
        <p className={styles.error} role="alert">
          Write at least {MIN_RECOMMENDATION} characters to submit.
        </p>
      ) : null}

      {declining ? (
        <div className={styles.decline}>
          <label className={styles.label} htmlFor="decline-reason">
            Reason (optional, private - never shown to the candidate)
          </label>
          <Input.TextArea
            id="decline-reason"
            rows={3}
            maxLength={MAX_DECLINE_REASON}
            showCount
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <Flex gap={8}>
            <Button onClick={() => setDeclining(false)}>Back</Button>
            <Button danger loading={decline.isPending} onClick={onDecline}>
              Confirm decline
            </Button>
          </Flex>
        </div>
      ) : (
        <Flex gap={8} className={styles.actions}>
          <Button onClick={() => setDeclining(true)}>Decline</Button>
          <Button
            type="primary"
            loading={submit.isPending}
            disabled={text.trim().length < MIN_RECOMMENDATION}
            onClick={onSubmit}
          >
            Submit {kind.noun}
          </Button>
        </Flex>
      )}
    </div>
  )
}

/** Either side, while it's still live: requested or submitted (5C.5). */
function WithdrawButton({ id, kind }) {
  const { message, modal } = App.useApp()
  const withdraw = useWithdrawRecommendation(kind)

  const confirm = () =>
    modal.confirm({
      title: 'Withdraw this?',
      content: 'This cannot be undone.',
      okText: 'Withdraw',
      okButtonProps: { danger: true },
      onOk: () =>
        withdraw.mutateAsync(id).catch((error) => {
          message.error(getApiErrorMessage(error, 'Could not withdraw. Please try again.'))
        }),
    })

  return (
    <Button danger loading={withdraw.isPending} onClick={confirm}>
      Withdraw
    </Button>
  )
}

/** The candidate's consent screen: agree (it reaches the company) or decline (5B.4). */
function ConsentActions({ recommendation, kind }) {
  const { message } = App.useApp()
  const accept = useAcceptRecommendation(kind)
  const decline = useDeclineRecommendation(kind)
  const [declining, setDeclining] = useState(false)
  const [reason, setReason] = useState('')

  const onAccept = () => {
    accept.mutate(recommendation.id, {
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not agree to this. Please try again.')),
    })
  }

  const onDecline = () => {
    decline.mutate(
      { id: recommendation.id, reason: reason.trim() },
      {
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not decline. Please try again.')),
      },
    )
  }

  if (declining) {
    return (
      <div className={styles.card}>
        <label className={styles.label} htmlFor="consent-decline-reason">
          Reason (optional, private)
        </label>
        <Input.TextArea
          id="consent-decline-reason"
          rows={3}
          maxLength={MAX_DECLINE_REASON}
          showCount
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
        <Flex gap={8} className={styles.actions}>
          <Button onClick={() => setDeclining(false)}>Back</Button>
          <Button danger loading={decline.isPending} onClick={onDecline}>
            Confirm decline
          </Button>
        </Flex>
      </div>
    )
  }

  return (
    <Flex gap={8} className={styles.actions}>
      <Button onClick={() => setDeclining(true)}>Decline</Button>
      <Button type="primary" loading={accept.isPending} onClick={onAccept}>
        Agree to be put forward
      </Button>
    </Flex>
  )
}

/**
 * `/recommendations/:id` and `/referrals/:id` - one recommendation or
 * referral, as either side sees it: the endorser's review form while it's
 * pending, the candidate's consent screen for an offer, or the read-only
 * tracking view once answered. Also where a notification's link opens.
 */
function RecommendationDetailPage({ kind = RECOMMENDATION }) {
  const { message } = App.useApp()
  const { recommendationId } = useParams()
  const navigate = useNavigate()
  const {
    data: recommendation,
    isPending,
    isError,
    error,
    refetch,
  } = useRecommendation(recommendationId, kind)

  if (isPending) {
    return (
      <Flex justify="center" style={{ padding: 80 }}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (isError) {
    const missing = error?.response?.status === 404
    return (
      <div className={styles.page}>
        {missing ? (
          <div className={styles.gone}>
            <p className={styles.goneText}>
              That {kind.noun} doesn’t exist, or isn’t one of yours.
            </p>
            <Button type="primary" onClick={() => navigate(kind.home.to)}>
              {kind.home.label}
            </Button>
          </div>
        ) : (
          <Alert
            type="error"
            showIcon
            title={`Could not load this ${kind.noun}.`}
            action={<Button onClick={() => refetch()}>Retry</Button>}
          />
        )}
      </div>
    )
  }

  const isEndorser = recommendation.my_side === 'endorser'
  const other = isEndorser ? recommendation.candidate : recommendation.endorser
  // Once the company has answered, neither side can take it back.
  const canWithdraw =
    !recommendation.company_status &&
    ['requested', 'awaiting_consent', 'submitted'].includes(recommendation.status)

  return (
    <div className={styles.page}>
      <section className={styles.header}>
        <PersonAvatar person={other} />
        <div className={styles.who}>
          <h1 className={styles.name}>
            <Link to={`/profile/${other.user_id}`} className={styles.nameLink}>
              {other.full_name}
            </Link>
          </h1>
          <p className={styles.subline}>{personSubline(other)}</p>
        </div>
        <RecommendationStatusChip status={recommendation.status} />
      </section>

      <p className={styles.job}>{forJob(recommendation.job)}</p>

      {recommendation.company_status ? (
        <Alert
          type={recommendation.company_status === 'shortlisted' ? 'success' : 'info'}
          showIcon
          title={`${recommendation.job.company.name} ${COMPANY_ANSWERS[recommendation.company_status]}`}
        />
      ) : null}

      {recommendation.reference_code ? (
        <p className={styles.reference}>
          Reference code <strong>{recommendation.reference_code}</strong>
          {recommendation.bonus_eligible ? ' · Eligible for the referral bonus' : null}
        </p>
      ) : null}

      {recommendation.request_note ? (
        <div className={styles.card}>
          <h2 className={styles.cardTitle}>
            {isEndorser
              ? `${recommendation.candidate.full_name.split(' ')[0]}'s note`
              : 'Your note'}
          </h2>
          <p className={styles.note}>{recommendation.request_note}</p>
        </div>
      ) : null}

      {isEndorser && recommendation.status === 'requested' ? (
        <Button
          className={styles.cvButton}
          onClick={() => saveCv(recommendation.id, kind, message)}
        >
          <Icon src={fileIcon} size={16} />
          Download their CV
        </Button>
      ) : null}

      {isEndorser && recommendation.status === 'requested' ? (
        <ReviewForm recommendation={recommendation} kind={kind} />
      ) : null}

      {recommendation.recommendation ? (
        <div className={styles.card}>
          <h2 className={styles.cardTitle}>The {kind.noun}</h2>
          <p className={styles.note}>{recommendation.recommendation}</p>
        </div>
      ) : null}

      {recommendation.decline_reason ? (
        <div className={styles.card}>
          <h2 className={styles.cardTitle}>Your reason (private)</h2>
          <p className={styles.note}>{recommendation.decline_reason}</p>
        </div>
      ) : null}

      {recommendation.status === 'requested' && !isEndorser ? (
        <p className={styles.waiting}>Waiting for {other.full_name} to reply.</p>
      ) : null}

      {recommendation.status === 'awaiting_consent' && isEndorser ? (
        <p className={styles.waiting}>Waiting for {other.full_name} to agree.</p>
      ) : null}

      {recommendation.status === 'awaiting_consent' && !isEndorser ? (
        <>
          <p className={styles.waiting}>
            {other.full_name} {kind.past} you for this job. Reaching the company needs your
            agreement.
          </p>
          <ConsentActions recommendation={recommendation} kind={kind} />
        </>
      ) : null}

      {canWithdraw ? (
        <div className={styles.actions}>
          <WithdrawButton id={recommendation.id} kind={kind} />
        </div>
      ) : null}
    </div>
  )
}

export default RecommendationDetailPage
