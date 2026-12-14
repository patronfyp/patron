import { useState } from 'react'

import { EnvironmentFilled, ExportOutlined } from '@ant-design/icons'
import { App, Button } from 'antd'
import { useNavigate } from 'react-router-dom'

import coverGlow from '@/assets/brand/profile-cover-glow.svg'
import coverGrid from '@/assets/brand/profile-cover-grid.svg'
import building14Icon from '@/assets/icons/building-14.svg'
import capIcon from '@/assets/icons/cap-14.svg'
import checkIcon from '@/assets/icons/check-14.svg'
import clock12Icon from '@/assets/icons/clock-12.svg'
import penIcon from '@/assets/icons/pen-16.svg'
import shareIcon from '@/assets/icons/share-16.svg'
import { ConnectButton, useRelationship } from '@/features/connections'
import { RecommendSomeoneModal } from '@/features/recommendations'
import Icon from '@/shared/components/Icon/Icon'

import { useProfileTrust } from '../hooks/usePublicProfile'
import { profileLinks } from '../lib/portfolio'
import { initials, profilePhoto, shortUniversity, shortYear } from '../lib/profileView'

import CompletenessCard from './CompletenessCard'
import LinkIcon from './LinkIcon'
import ProfileChip from './ProfileChip'
import styles from './ProfileHeader.module.css'

/** LinkedIn and GitHub as marks, the portfolio by name. */
function Links({ profile }) {
  return profileLinks(profile).map((link) => (
    <a
      key={link.key}
      href={link.url}
      target="_blank"
      rel="noopener noreferrer"
      className={link.key === 'portfolio' ? styles.portfolio : styles.mark}
      aria-label={`Open ${link.label}`}
    >
      <LinkIcon kind={link.key} className={styles[link.key]} />
      {link.key === 'portfolio' ? (
        <>
          Portfolio <ExportOutlined aria-hidden="true" />
        </>
      ) : null}
    </a>
  ))
}

/** The trust chips: one each for the university and the employer. */
function TrustChips({ profile }) {
  const university = shortUniversity(profile.university)
  const year = shortYear(profile.graduation_year)

  return (
    <>
      {profile.university && profile.university_verified ? (
        <ProfileChip tone="alum" icon={capIcon} iconSize={14} large trust>
          {[university, year].filter(Boolean).join(' ')} · Verified
        </ProfileChip>
      ) : null}
      {profile.university && !profile.university_verified ? (
        <ProfileChip tone="warning" icon={clock12Icon} large>
          {university} · not verified
        </ProfileChip>
      ) : null}
      {profile.employer_name && profile.employer_verified ? (
        <ProfileChip tone="emp" icon={building14Icon} iconSize={14} large trust>
          {profile.employer_name} · Verified employee
        </ProfileChip>
      ) : null}
      {profile.employer_name && !profile.employer_verified ? (
        <ProfileChip tone="warning" icon={clock12Icon} large>
          {profile.employer_name} · not verified
        </ProfileChip>
      ) : null}
    </>
  )
}

/**
 * The identity card (Figma 14:191): cover, photo, name, headline, links and
 * trust chips, with the actions and, on your own, how complete it is.
 *
 * @param {object} props
 * @param {import('../api/profile.api').PublicProfile} props.profile
 * @param {boolean} [props.isOwn] - adds "Edit profile", for the signed-in person's own profile
 */
function ProfileHeader({ profile, isOwn = false }) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const photo = profilePhoto(profile)
  const isVerified = profile.university_verified || profile.employer_verified
  // Someone else's profile: where I stand with them, for the Connect button.
  const { data: relationship } = useRelationship(profile.user_id, { enabled: !isOwn })
  const { data: trust } = useProfileTrust(profile.user_id)
  const [recommending, setRecommending] = useState(false)

  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      message.success('Profile link copied')
    } catch {
      message.error('Could not copy the link')
    }
  }

  return (
    <section className={styles.card}>
      <div className={styles.cover}>
        <img className={styles.glow} src={coverGlow} alt="" />
        <img className={styles.grid} src={coverGrid} alt="" />
      </div>

      <div className={styles.identity}>
        <span className={styles.avatar}>
          {photo ? <img src={photo} alt={profile.full_name} /> : initials(profile.full_name)}
        </span>

        <div className={styles.text}>
          <div className={styles.nameRow}>
            <h1 className={styles.name}>{profile.full_name}</h1>
            {isVerified ? (
              <span className={styles.tick} role="img" aria-label="Verified">
                <Icon src={checkIcon} size={14} />
              </span>
            ) : null}
          </div>
          {profile.headline ? <p className={styles.headline}>{profile.headline}</p> : null}
          {profile.city || trust?.open_to?.desired_roles.length ? (
            <div className={styles.line}>
              {profile.city ? (
                <span className={styles.city}>
                  <EnvironmentFilled aria-hidden="true" /> {profile.city}
                </span>
              ) : null}
              {trust?.open_to?.desired_roles.length ? (
                <ProfileChip tone="success" large>
                  Open to Work
                </ProfileChip>
              ) : null}
            </div>
          ) : null}
          {relationship?.mutual_count ? (
            <p className={styles.mutual}>
              {relationship.mutual_count} mutual{' '}
              {relationship.mutual_count === 1 ? 'connection' : 'connections'}
            </p>
          ) : null}
          <div className={styles.line}>
            <Links profile={profile} />
            <TrustChips profile={profile} />
          </div>
        </div>

        <div className={styles.aside}>
          <div className={styles.actions}>
            <Button className={styles.share} onClick={handleShare}>
              <Icon src={shareIcon} size={16} />
              Share profile
            </Button>
            {isOwn ? (
              <Button
                type="primary"
                className={styles.edit}
                onClick={() => navigate('/profile/edit')}
              >
                <Icon src={penIcon} size={16} />
                Edit profile
              </Button>
            ) : relationship ? (
              <>
                <ConnectButton
                  userId={profile.user_id}
                  status={relationship.status}
                  requestId={relationship.request_id}
                />
                {relationship.status === 'connected' ? (
                  <Button onClick={() => setRecommending(true)}>Recommend for a job</Button>
                ) : null}
              </>
            ) : null}
          </div>
          {isOwn ? <CompletenessCard /> : null}
        </div>
      </div>

      {!isOwn ? (
        <RecommendSomeoneModal
          open={recommending}
          onClose={() => setRecommending(false)}
          candidate={{ user_id: profile.user_id, full_name: profile.full_name }}
        />
      ) : null}
    </section>
  )
}

export default ProfileHeader
