import { useState } from 'react'

import { App, Button } from 'antd'

import checkCircleIcon from '@/assets/icons/check-circle-16.svg'
import { useAuthStore } from '@/features/auth'
import { EmailCodeVerification } from '@/features/onboarding'
import {
  getVerificationErrorMessage,
  useConfirmVerificationCode,
  useSendVerificationCode,
} from '@/features/verification'
import Icon from '@/shared/components/Icon/Icon'
import OtpInput from '@/shared/components/OtpInput/OtpInput'

import styles from './VerifyEmails.module.css'

function Verified({ email }) {
  return (
    <p className={styles.verified}>
      <Icon src={checkCircleIcon} className={styles.tick} />
      <span>
        <strong>{email}</strong> is verified
      </span>
    </p>
  )
}

/** The sign-up address: a code to it, entered here. */
function AccountEmail({ status }) {
  const { message } = App.useApp()
  const user = useAuthStore((state) => state.user)
  const setUser = useAuthStore((state) => state.setUser)
  const [code, setCode] = useState('')
  const [sent, setSent] = useState(false)
  const send = useSendVerificationCode()
  const confirm = useConfirmVerificationCode()

  if (status.email_verified) return <Verified email={status.email} />

  const sendCode = () =>
    send.mutate(
      { email: status.email, kind: 'account' },
      {
        onSuccess: () => setSent(true),
        onError: (error) => {
          // A code sent a moment ago (429) is still valid.
          if (error.response?.status === 429) setSent(true)
          else message.error(getVerificationErrorMessage(error))
        },
      },
    )

  const confirmCode = (value) =>
    confirm.mutate(
      { email: status.email, kind: 'account', code: value },
      {
        onSuccess: () => {
          setUser({ ...user, is_email_verified: true })
          message.success('Your email is verified')
        },
        onError: (error) => {
          message.error(getVerificationErrorMessage(error))
          setCode('')
        },
      },
    )

  return (
    <div className={styles.row}>
      <p className={styles.text}>
        Your sign-up email, <strong>{status.email}</strong>, is not verified yet.
      </p>
      {sent ? (
        <>
          <span className={styles.label}>Enter the 6-digit code we sent</span>
          <OtpInput
            value={code}
            onChange={setCode}
            onComplete={confirmCode}
            disabled={confirm.isPending}
            status={confirm.isError ? 'error' : undefined}
            ariaLabel="Sign-up email verification code"
          />
        </>
      ) : (
        <Button onClick={sendCode} loading={send.isPending}>
          Send a code
        </Button>
      )}
    </div>
  )
}

/**
 * Every email we can check (#225 follow-up): the sign-up address, the
 * university and the work email. Until now they could only be verified during
 * onboarding, so "Verify your email" on Home led nowhere.
 *
 * @param {object} props
 * @param {import('@/features/verification/api/verification.api').VerificationStatus} props.status
 * @param {import('@/features/onboarding/api/onboarding.api').Profile} props.profile
 */
function VerifyEmails({ status, profile }) {
  return (
    <div className={styles.list}>
      <div className={styles.item}>
        <h3 className={styles.heading}>Sign-up email</h3>
        <AccountEmail status={status} />
      </div>

      <div className={styles.item}>
        <h3 className={styles.heading}>University email</h3>
        {status.university_email ? (
          <Verified email={status.university_email.email} />
        ) : profile.university ? (
          <EmailCodeVerification
            kind="university"
            label="University email"
            placeholder="you@university.edu.pk"
            helpText={`An address at ${profile.university}.`}
          />
        ) : (
          <p className={styles.text}>Add your university in the Profile section first.</p>
        )}
      </div>

      <div className={styles.item}>
        <h3 className={styles.heading}>Work email</h3>
        {status.employer_email ? (
          <Verified email={status.employer_email.email} />
        ) : (
          <EmailCodeVerification
            kind="employer"
            label="Work email"
            placeholder="you@company.com"
            helpText="Your company address, not a personal one. It proves where you work."
          />
        )}
      </div>
    </div>
  )
}

export default VerifyEmails
