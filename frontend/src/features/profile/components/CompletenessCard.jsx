import { Popover, Progress } from 'antd'
import { Link } from 'react-router-dom'

import { profileStrength, useProfile } from '@/features/onboarding'
import { useVerificationStatus } from '@/features/verification'

import styles from './ProfileHeader.module.css'

/** On your own profile: how complete it is and what to add next (#264). */
function CompletenessCard() {
  const { data: profile } = useProfile()
  const { data: status } = useVerificationStatus()
  if (!profile?.skills || !status) return null

  const strength = profileStrength(profile, status)
  const todo = (
    <ul className={styles.todo}>
      {strength.missing.map((item) => (
        <li key={item.todo}>
          <Link to={item.to}>{item.todo}</Link>
        </li>
      ))}
    </ul>
  )

  return (
    <div className={styles.complete}>
      <Progress
        type="circle"
        size={60}
        percent={strength.percent}
        strokeColor="var(--patron-accent-primary)"
        format={(percent) => `${percent}%`}
      />
      <div>
        <h2 className={styles.completeTitle}>
          {strength.remaining ? `Profile ${strength.percent}% complete` : 'Profile complete'}
        </h2>
        {strength.remaining ? (
          <Popover trigger="click" content={todo} placement="bottomRight">
            <button type="button" className={styles.completeMore}>
              See what’s missing ({strength.remaining})
            </button>
          </Popover>
        ) : (
          <p className={styles.completeText}>Everything is filled in.</p>
        )}
      </div>
    </div>
  )
}

export default CompletenessCard
