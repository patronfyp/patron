import { SafetyCertificateOutlined } from '@ant-design/icons'
import { Link } from 'react-router-dom'

import checkCircleIcon from '@/assets/icons/check-circle-16.svg'
import clockIcon from '@/assets/icons/clock-16.svg'
import linkIcon from '@/assets/icons/link-16.svg'
import Icon from '@/shared/components/Icon/Icon'

import { safeWebUrl, shortUniversity } from '../lib/profileView'

import ProfileCard from './ProfileCard'
import ProfileChip from './ProfileChip'
import styles from './VerificationCard.module.css'

/** `href` opens another site in a new tab; `to` goes somewhere in the app. */
function VerificationRow({ icon, tone, title, detail, chip, href, to, label }) {
  const content = (
    <>
      <Icon src={icon} size={16} className={styles[tone]} />
      <span className={styles.text}>
        <span className={styles.title}>{title}</span>
        <span className={styles.detail}>{detail}</span>
      </span>
      {chip}
    </>
  )
  const action = `${styles.row} ${styles.link}`

  return (
    <li>
      {href ? (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className={action}
          aria-label={label}
        >
          {content}
        </a>
      ) : to ? (
        <Link to={to} className={action} aria-label={label}>
          {content}
        </Link>
      ) : (
        <span className={styles.row}>{content}</span>
      )}
    </li>
  )
}

/** One row per check we hold something for: university, employer, LinkedIn. */
function verificationRows(profile, isOwn) {
  const rows = []

  const check = (isVerified) =>
    isVerified
      ? {
          icon: checkCircleIcon,
          tone: 'success',
          chip: <ProfileChip tone="success">Verified</ProfileChip>,
        }
      : {
          icon: clockIcon,
          tone: 'warning',
          chip: <ProfileChip tone="warning">Not verified</ProfileChip>,
        }

  if (profile.university) {
    rows.push({
      key: 'university',
      title: `University · ${shortUniversity(profile.university)}`,
      detail: profile.university_verified ? 'University email' : 'Not verified yet',
      ...(isOwn && !profile.university_verified
        ? { to: '/profile/edit#emails', label: 'Verify your university email' }
        : {}),
      ...check(profile.university_verified),
    })
  }

  if (profile.employer_name) {
    rows.push({
      key: 'employer',
      title: `Employer · ${profile.employer_name}`,
      detail: profile.employer_verified ? 'Work email' : 'Not verified yet',
      ...(isOwn && !profile.employer_verified
        ? { to: '/profile/edit#emails', label: 'Verify your work email' }
        : {}),
      ...check(profile.employer_verified),
    })
  }

  const linkedin = safeWebUrl(profile.linkedin_url)
  if (linkedin) {
    rows.push({
      key: 'linkedin',
      icon: linkIcon,
      tone: 'accent',
      title: 'LinkedIn',
      href: linkedin,
      label: 'LinkedIn',
      detail: 'Profile linked',
      chip: <ProfileChip tone="accent">Linked</ProfileChip>,
    })
  }

  return rows
}

/** Figma Verification center (14:317). */
function VerificationCard({ profile, isOwn = false }) {
  const rows = verificationRows(profile, isOwn)

  return (
    <ProfileCard
      id="verification"
      title="Verification center"
      icon={<SafetyCertificateOutlined />}
      column="side"
    >
      {rows.length ? (
        <ul className={styles.rows}>
          {rows.map(({ key, ...row }) => (
            <VerificationRow key={key} {...row} />
          ))}
        </ul>
      ) : (
        <p className={styles.empty}>Nothing to verify yet.</p>
      )}
    </ProfileCard>
  )
}

export default VerificationCard
