import awardIcon from '@/assets/icons/award-20.svg'
import bellIcon from '@/assets/icons/bell-16.svg'
import briefcaseIcon from '@/assets/icons/briefcase.svg'
import userCheckIcon from '@/assets/icons/user-check.svg'
import usersIcon from '@/assets/icons/users-16.svg'
import { useAuthStore } from '@/features/auth'
import { useMyCompany } from '@/features/companies'
import { useConnectionCount, useConnectionRequests } from '@/features/connections'
import { RecommendedJobs, useCompanyJobs } from '@/features/jobs'
import { useUnreadCount } from '@/features/notifications'
import { profileStrength, useProfile } from '@/features/onboarding'
import { usePendingReviewCount } from '@/features/recommendations'
import { useVerificationStatus } from '@/features/verification'
import StatCard from '@/shared/components/StatCard/StatCard'

import ReadinessCard from '../components/ReadinessCard'
import RecentActivity from '../components/RecentActivity'

import styles from './HomePage.module.css'

/** A recruiter's open jobs, leading to the company's job list. */
function OpenJobsStat() {
  const { data } = useCompanyJobs('open')
  return (
    <StatCard
      label="Open jobs"
      value={data?.pages[0]?.total}
      icon={briefcaseIcon}
      tone="accent"
      caption="Your company’s live postings"
      to="/company/jobs"
    />
  )
}

/** Recommendations and referrals waiting for this person's answer. */
function WaitingForYouStat() {
  const { data } = usePendingReviewCount()
  return (
    <StatCard
      label="Waiting for you"
      value={data}
      icon={awardIcon}
      tone={data ? 'warning' : 'neutral'}
      caption={data ? 'Requests to answer' : 'Nothing to answer right now'}
      to="/recommendations?tab=received"
    />
  )
}

/**
 * The signed-in home (Figma Candidate · Overview, 10:2), with real data only:
 * profile readiness and recommended jobs for candidates, network and
 * notification counts, and the latest activity. Figma's referrals and profile
 * views join once those features exist - never with made-up numbers.
 */
function HomePage() {
  const user = useAuthStore((state) => state.user)
  const { data: profile } = useProfile()
  const { data: status } = useVerificationStatus()
  const { data: connections } = useConnectionCount()
  const { data: requests } = useConnectionRequests('received')
  const { data: unread } = useUnreadCount()

  // Profile strength measures a candidate's profile (CV, skills, roles).
  const isCandidate = user?.roles?.includes('candidate')
  const isReferrer = user?.roles?.includes('referrer')
  const isRecruiter = user?.roles?.includes('recruiter')
  const { data: company } = useMyCompany({ enabled: Boolean(isRecruiter) })
  const waiting = requests?.length

  return (
    <div className={styles.page}>
      {isCandidate && profile && status ? (
        <ReadinessCard
          strength={profileStrength(profile, status)}
          status={status}
          profilePath={`/profile/${user.id}`}
        />
      ) : null}

      {isCandidate ? <RecommendedJobs /> : null}

      <div className={styles.columns}>
        <div className={styles.stats}>
          {isRecruiter && company ? <OpenJobsStat /> : null}
          {isReferrer ? <WaitingForYouStat /> : null}
          <StatCard
            label="Connections"
            value={connections}
            icon={usersIcon}
            tone="accent"
            caption="People you’re connected with"
            to="/connections"
          />
          <StatCard
            label="Requests waiting"
            value={waiting}
            icon={userCheckIcon}
            tone="warning"
            caption={waiting ? 'People who want to connect' : 'No one is waiting on you'}
            to="/connections?tab=requests"
          />
          <StatCard
            label="Unread notifications"
            value={unread}
            icon={bellIcon}
            caption="Open the bell to catch up"
          />
        </div>
        <RecentActivity />
      </div>
    </div>
  )
}

export default HomePage
