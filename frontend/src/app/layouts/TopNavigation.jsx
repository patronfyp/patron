import { Dropdown } from 'antd'
import { Link } from 'react-router-dom'

import chevronRightIcon from '@/assets/icons/chevron-right-12.svg'
import menuIcon from '@/assets/icons/menu-18.svg'
import searchIcon from '@/assets/icons/search-15.svg'
import { useAuthStore } from '@/features/auth'
import { NotificationBell } from '@/features/notifications'
import { useProfile } from '@/features/onboarding'
import { fileUrl } from '@/shared/api/fileUrl'
import Icon from '@/shared/components/Icon/Icon'

import { getFirstName, getGreeting, getInitials } from './greeting'
import styles from './TopNavigation.module.css'
import { useAccountMenu } from './useAccountMenu'

/**
 * A crumb is a label, or `{ label, to }` for one you can go back to. `:me` in
 * `to` stands for the signed-in user's id, so a route can point at "my profile".
 */
function crumbOf(item, userId) {
  if (typeof item === 'string') return { label: item, to: null }
  return { label: item.label, to: item.to?.replace(':me', userId ?? '') ?? null }
}

/**
 * The top bar of every signed-in page (Figma 7:648): breadcrumb and heading;
 * search, notifications and the account menu. Below 960px the sidebar is gone,
 * so a menu button opens it instead.
 *
 * @param {object} props
 * @param {(string | { label: string, to?: string })[]} props.breadcrumb - outermost first;
 *   the last is the current page and is never a link
 * @param {string | null} [props.title] - the heading; defaults to "Good morning, <first name>";
 *   `null` leaves it out, for a page with a heading of its own (Profile, 14:2)
 * @param {() => void} props.onSearch
 * @param {() => void} [props.onMenu] - opens the navigation on a narrow screen
 */
function TopNavigation({ breadcrumb, title, onSearch, onMenu }) {
  const user = useAuthStore((state) => state.user)
  const { data: profile } = useProfile()
  const menu = useAccountMenu()

  const firstName = getFirstName(user?.full_name)
  const greeting = firstName ? `${getGreeting()}, ${firstName}` : getGreeting()
  const heading = title === undefined ? greeting : title
  const photo = fileUrl(profile?.photo_url) ?? user?.avatar_url
  const crumbs = breadcrumb.map((item) => crumbOf(item, user?.id))

  return (
    <header className={styles.bar}>
      <div className={styles.start}>
        {onMenu ? (
          <button
            type="button"
            className={styles.menu}
            onClick={onMenu}
            aria-label="Open navigation"
          >
            <Icon src={menuIcon} size={18} />
          </button>
        ) : null}
        <div className={styles.heading}>
          <nav aria-label="Breadcrumb">
            <ol className={styles.breadcrumb}>
              {crumbs.map((crumb, index) => {
                const isCurrent = index === crumbs.length - 1
                return (
                  <li
                    key={`${index}-${crumb.label}`}
                    className={styles.crumb}
                    aria-current={isCurrent ? 'page' : undefined}
                  >
                    {index > 0 ? <Icon src={chevronRightIcon} size={12} /> : null}
                    {crumb.to && !isCurrent ? (
                      <Link to={crumb.to} className={styles.crumbLink}>
                        {crumb.label}
                      </Link>
                    ) : (
                      crumb.label
                    )}
                  </li>
                )
              })}
            </ol>
          </nav>
          {heading === null ? null : <h1 className={styles.title}>{heading}</h1>}
        </div>
      </div>

      <div className={styles.actions}>
        <button type="button" className={styles.search} onClick={onSearch}>
          <Icon src={searchIcon} size={15} />
          <span className={styles.placeholder}>Search jobs, people, companies</span>
          <kbd className={styles.key}>⌘K</kbd>
        </button>

        <NotificationBell />

        <Dropdown menu={menu} trigger={['click']} placement="bottomRight">
          <button
            type="button"
            className={styles.avatar}
            aria-label={`Your account, ${user?.full_name ?? ''}`.replace(/, $/, '')}
          >
            {photo ? (
              <img className={styles.photo} src={photo} alt="" />
            ) : (
              getInitials(user?.full_name)
            )}
          </button>
        </Dropdown>
      </div>
    </header>
  )
}

export default TopNavigation
