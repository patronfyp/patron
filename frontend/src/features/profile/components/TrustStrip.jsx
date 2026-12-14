import { CheckCircleFilled, LikeOutlined, SendOutlined, TeamOutlined } from '@ant-design/icons'
import { Link } from 'react-router-dom'

import { useProfileTrust } from '../hooks/usePublicProfile'
import { scrollToSection } from '../lib/portfolio'

import ProfileChip from './ProfileChip'
import styles from './Trust.module.css'

const COMMON = { university: 'Same university as you', employer: 'Same employer as you' }

const toRecommendations = () => scrollToSection('recommendations')

/** A count; it is a link or a button when there is somewhere to go. */
function Count({ value, one, many, icon, to, onClick }) {
  const content = (
    <>
      <strong>{value}</strong>
      <i className={styles.countIcon} aria-hidden="true">
        {icon}
      </i>
      <span>{value === 1 ? one : many}</span>
    </>
  )
  const action = `${styles.count} ${styles.action}`

  return (
    <li>
      {to ? (
        <Link to={to} className={action}>
          {content}
        </Link>
      ) : onClick ? (
        <button type="button" className={action} onClick={onClick}>
          {content}
        </button>
      ) : (
        <span className={styles.count}>{content}</span>
      )}
    </li>
  )
}

/** At a glance: who vouched, how connected, verified, and what you share (#260, #263). */
function TrustStrip({ profile, isOwn = false }) {
  const { data } = useProfileTrust(profile.user_id)
  if (!data?.shown) return null

  // The card is only there when there is a recommendation to show.
  const scroll = data.shown.length ? toRecommendations : undefined

  return (
    <section className={styles.strip} aria-label="Trust">
      <ul className={styles.counts}>
        <Count
          value={data.recommendations}
          one="recommendation"
          icon={<LikeOutlined />}
          many="recommendations"
          onClick={scroll}
          to={isOwn && !scroll ? '/recommendations?tab=sent' : undefined}
        />
        <Count
          value={data.referrals}
          one="referral"
          icon={<SendOutlined />}
          many="referrals"
          to={isOwn ? '/referrals?tab=sent' : undefined}
        />
        <Count
          value={data.connections}
          one="connection"
          icon={<TeamOutlined />}
          many="connections"
          to={isOwn ? '/connections' : undefined}
        />
      </ul>
      <div className={styles.chips}>
        {profile.university_verified ? (
          <ProfileChip tone="success" large>
            <CheckCircleFilled aria-hidden="true" /> Verified university
          </ProfileChip>
        ) : null}
        {profile.employer_verified ? (
          <ProfileChip tone="success" large>
            <CheckCircleFilled aria-hidden="true" /> Verified employer
          </ProfileChip>
        ) : null}
        {data.in_common.map((kind) => (
          <ProfileChip key={kind} tone="accent">
            {COMMON[kind]}
          </ProfileChip>
        ))}
      </div>
    </section>
  )
}

export default TrustStrip
