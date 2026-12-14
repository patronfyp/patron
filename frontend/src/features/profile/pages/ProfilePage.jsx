import { Button, Flex, Result, Spin } from 'antd'
import { Link, useParams } from 'react-router-dom'

import { useAuthStore } from '@/features/auth'

import AboutCard from '../components/AboutCard'
import AchievementsCard from '../components/AchievementsCard'
import CertificationsCard from '../components/CertificationsCard'
import ConnectCard from '../components/ConnectCard'
import CvSectionsSwitch from '../components/CvSectionsSwitch'
import EducationCard from '../components/EducationCard'
import ExperienceCard from '../components/ExperienceCard'
import LanguagesCard from '../components/LanguagesCard'
import OpenToCard from '../components/OpenToCard'
import ProfileHeader from '../components/ProfileHeader'
import ProfileRecommendations from '../components/ProfileRecommendations'
import ProjectsCard from '../components/ProjectsCard'
import SectionTabs from '../components/SectionTabs'
import SkillsCard from '../components/SkillsCard'
import TrustScoreCard from '../components/TrustScoreCard'
import TrustStrip from '../components/TrustStrip'
import VerificationCard from '../components/VerificationCard'
import { useProfilePortfolio, useProfileTrust, usePublicProfile } from '../hooks/usePublicProfile'

import styles from './ProfilePage.module.css'

/** `/profile/:userId` - someone's public profile (Figma "Candidate · Profile", 14:2). */
function ProfilePage() {
  const { userId } = useParams()
  const currentUserId = useAuthStore((state) => state.user?.id)
  const { data: profile, isPending, isError, error, refetch } = usePublicProfile(userId)

  if (isPending) {
    return (
      <Flex justify="center" role="status" aria-label="Loading profile" style={{ padding: 80 }}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (isError) {
    // 404: no such user, or a deactivated one. 422: the id is not a UUID, so
    // it cannot be anyone's. Neither will answer differently on a retry.
    const status = error?.response?.status
    if (status === 404 || status === 422) {
      return (
        <div className={styles.page}>
          <Result
            status="404"
            title="Profile not found"
            subTitle="This profile does not exist, or the account is no longer active."
            extra={
              <Link to="/">
                <Button type="primary">Back to home</Button>
              </Link>
            }
          />
        </div>
      )
    }

    return (
      <div className={styles.page}>
        <Result
          status="error"
          title="Could not load this profile"
          subTitle="Check your connection and try again."
          extra={
            <Button type="primary" onClick={() => refetch()}>
              Retry
            </Button>
          }
        />
      </div>
    )
  }

  return <Profile profile={profile} isOwn={userId === currentUserId} />
}

/** The page once the profile is here: header, counts, tabs, then two columns. */
function Profile({ profile, isOwn }) {
  const userId = profile.user_id
  const { data: trust } = useProfileTrust(userId)
  const { data: portfolio } = useProfilePortfolio(userId)
  const {
    experience = [],
    education = [],
    projects = [],
    certifications = [],
    languages = [],
    achievements = [],
  } = portfolio ?? {}

  // A tab only for what is on the page: your own has every section.
  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'experience', label: 'Experience' },
    { id: 'education', label: 'Education' },
    { id: 'skills', label: 'Skills' },
    (isOwn || projects.length > 0) && { id: 'projects', label: 'Projects' },
    (isOwn || certifications.length > 0) && { id: 'certifications', label: 'Certifications' },
    (isOwn || achievements.length > 0) && { id: 'achievements', label: 'Achievements' },
    (isOwn || languages.length > 0) && { id: 'languages', label: 'Languages' },
    trust?.shown?.length > 0 && { id: 'recommendations', label: 'Recommendations' },
    { id: 'trust', label: 'Trust & Referrals' },
  ].filter(Boolean)

  return (
    <div className={styles.page} id="overview">
      <ProfileHeader profile={profile} isOwn={isOwn} />
      <TrustStrip profile={profile} isOwn={isOwn} />
      <SectionTabs tabs={tabs} />
      <div className={styles.columns}>
        <div className={styles.main}>
          {isOwn ? <CvSectionsSwitch /> : null}
          <AboutCard bio={profile.bio} isOwn={isOwn} />
          <ExperienceCard profile={profile} entries={experience} isOwn={isOwn} />
          <EducationCard profile={profile} entries={education} isOwn={isOwn} />
          <ProjectsCard projects={projects} isOwn={isOwn} />
          <SkillsCard skills={profile.skills} isOwn={isOwn} />
          <CertificationsCard certifications={certifications} isOwn={isOwn} />
          <AchievementsCard sections={achievements} isOwn={isOwn} />
          <LanguagesCard languages={languages} isOwn={isOwn} />
          <ProfileRecommendations userId={userId} isOwn={isOwn} />
        </div>
        <div className={styles.side}>
          <OpenToCard userId={userId} isOwn={isOwn} />
          <VerificationCard profile={profile} isOwn={isOwn} />
          <TrustScoreCard profile={profile} />
          <ConnectCard profile={profile} isOwn={isOwn} />
        </div>
      </div>
    </div>
  )
}

export default ProfilePage
