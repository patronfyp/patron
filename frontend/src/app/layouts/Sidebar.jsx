import { Dropdown } from 'antd'
import { Link, NavLink, useNavigate } from 'react-router-dom'

import patronMark from '@/assets/brand/patron-mark.svg'
import awardIcon from '@/assets/icons/award-20.svg'
import briefcaseIcon from '@/assets/icons/briefcase.svg'
import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import fileIcon from '@/assets/icons/file-18.svg'
import homeIcon from '@/assets/icons/home-16.svg'
import searchIcon from '@/assets/icons/search-15.svg'
import shareIcon from '@/assets/icons/share-16.svg'
import userIcon from '@/assets/icons/user-16.svg'
import usersIcon from '@/assets/icons/users-16.svg'
import { useAuthStore, useLogout } from '@/features/auth'
import { useMyCompany } from '@/features/companies'
import { useConnectionRequests } from '@/features/connections'
import { useProfile } from '@/features/onboarding'
import { usePendingReviewCount } from '@/features/recommendations'
import { fileUrl } from '@/shared/api/fileUrl'
import Icon from '@/shared/components/Icon/Icon'

import { getInitials } from './greeting'
import styles from './Sidebar.module.css'

const ROLE_LABELS = {
  candidate: 'Candidate',
  referrer: 'Referrer',
  recruiter: 'Recruiter',
  admin: 'Admin',
}

/**
 * Only pages that exist. Figma's Applications, Alumni and AI Assistant join
 * as they are built - never as dead links.
 *
 * @param {string | undefined} userId
 * @param {boolean} inCompany - company members also get their company's jobs
 */
function navItems(userId, inCompany) {
  return [
    { to: '/', label: 'Overview', icon: homeIcon, end: true },
    { to: '/jobs', label: 'Jobs', icon: briefcaseIcon },
    ...(inCompany ? [{ to: '/company/jobs', label: 'Company jobs', icon: briefcaseIcon }] : []),
    { to: '/connections', label: 'Connections', icon: usersIcon, badge: 'requests' },
    { to: '/recommendations', label: 'Recommendations', icon: awardIcon, badge: 'recommendations' },
    { to: '/referrals', label: 'Referrals', icon: shareIcon },
    { to: '/cvs', label: 'CV Builder', icon: fileIcon },
    { to: `/profile/${userId}`, label: 'Profile', icon: userIcon },
  ]
}

/** The signed-in user's photo, or their initials on the accent gradient. */
function Avatar({ name, photoUrl }) {
  return (
    <span className={styles.avatar} aria-hidden="true">
      {photoUrl ? <img className={styles.photo} src={photoUrl} alt="" /> : getInitials(name)}
    </span>
  )
}

/**
 * The left sidebar of every signed-in page (Figma Sidebar / Candidate, 7:647):
 * logo, search, the workspace links, and the account menu at the bottom.
 */
function Sidebar({ onSearch }) {
  const navigate = useNavigate()
  const logout = useLogout()
  const user = useAuthStore((state) => state.user)
  const { data: profile } = useProfile()
  // The Connections link's chip: how many people are waiting for an answer.
  const { data: waiting } = useConnectionRequests('received')
  // The Recommendations link's chip: how many I'm asked to write.
  const { data: pendingReview } = usePendingReviewCount()
  const badgeCounts = { requests: waiting?.length, recommendations: pendingReview }
  // Only recruiters can be in a company, so no one else asks.
  const isRecruiter = user?.roles?.includes('recruiter') ?? false
  const { data: company } = useMyCompany({ enabled: isRecruiter })

  // The headline under the name, as Figma shows it; the role until one is written.
  const subline = profile?.headline || ROLE_LABELS[user?.roles?.[0]] || ''

  const menu = {
    items: [
      { key: 'profile', label: 'View profile' },
      { key: 'edit', label: 'Edit profile' },
      { key: 'settings', label: 'Settings' },
      { type: 'divider' },
      { key: 'logout', label: 'Sign out', danger: true },
    ],
    onClick: ({ key }) => {
      if (key === 'logout') logout()
      if (key === 'profile') navigate(`/profile/${user?.id}`)
      if (key === 'edit') navigate('/profile/edit')
      if (key === 'settings') navigate('/settings')
    },
  }

  return (
    <aside className={styles.sidebar} aria-label="Main">
      <div className={styles.logo}>
        <img src={patronMark} alt="" width={26} height={26} />
        <span className={styles.wordmark}>PATRON</span>
      </div>

      <button type="button" className={styles.search} onClick={onSearch}>
        <Icon src={searchIcon} size={15} />
        <span className={styles.searchText}>Search PATRON</span>
        <kbd className={styles.key}>⌘K</kbd>
      </button>

      <p className={styles.section}>Your workspace</p>

      <nav aria-label="Workspace">
        <ul className={styles.nav}>
          {navItems(user?.id, Boolean(isRecruiter && company)).map((item) => {
            const count = item.badge ? badgeCounts[item.badge] : undefined
            return (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    isActive ? `${styles.link} ${styles.linkActive}` : styles.link
                  }
                >
                  <Icon src={item.icon} className={styles.linkIcon} />
                  <span className={styles.linkLabel}>{item.label}</span>
                  {count ? (
                    <span className={styles.badge} aria-label={`${count} waiting`}>
                      {count}
                    </span>
                  ) : null}
                </NavLink>
              </li>
            )
          })}
        </ul>
      </nav>

      <footer className={styles.footer}>
        <Link to="/terms">Terms</Link>
        <Link to="/privacy">Privacy</Link>
      </footer>

      <Dropdown menu={menu} trigger={['click']} placement="topLeft">
        <button type="button" className={styles.account} aria-label="Account menu">
          <Avatar
            name={user?.full_name}
            photoUrl={fileUrl(profile?.photo_url) ?? user?.avatar_url}
          />
          <span className={styles.who}>
            <span className={styles.name}>{user?.full_name}</span>
            {subline ? <span className={styles.subline}>{subline}</span> : null}
          </span>
          <Icon src={chevronDownIcon} className={styles.chevron} />
        </button>
      </Dropdown>
    </aside>
  )
}

export default Sidebar
