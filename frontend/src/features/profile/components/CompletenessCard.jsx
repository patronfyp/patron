import { Progress } from 'antd'
import { Link } from 'react-router-dom'

import { profileStrength, useProfile } from '@/features/onboarding'
import { useVerificationStatus } from '@/features/verification'

import ProfileCard from './ProfileCard'
import styles from './Trust.module.css'

/** On your own profile: how complete it is and what to add next (#264). */
function CompletenessCard() {
  const { data: profile } = useProfile()
  const { data: status } = useVerificationStatus()
  if (!profile?.skills || !status) return null

  const strength = profileStrength(profile, status)
  if (strength.remaining === 0) return null

  return (
    <ProfileCard title={`Your profile is ${strength.percent}% complete`} column="side">
      <Progress percent={strength.percent} showInfo={false} size="small" />
      <ul className={styles.todo}>
        {strength.missing.map((item) => (
          <li key={item.todo}>
            <Link to={item.to}>{item.todo}</Link>
          </li>
        ))}
      </ul>
    </ProfileCard>
  )
}

export default CompletenessCard
