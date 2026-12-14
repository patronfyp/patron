import { Link } from 'react-router-dom'

import { profileLinks } from '../lib/portfolio'

import LinkIcon from './LinkIcon'
import ProfileCard from './ProfileCard'
import styles from './Side.module.css'

/** The person's own links, as buttons. */
function ConnectCard({ profile, isOwn = false }) {
  const links = profileLinks(profile)
  if (!links.length && !isOwn) return null

  return (
    <ProfileCard title="Connect with me" column="side">
      {links.length ? (
        <div className={styles.connect}>
          {links.map((link) => (
            <a
              key={link.key}
              href={link.url}
              target="_blank"
              rel="noopener noreferrer"
              className={styles.button}
              aria-label={`${link.label} of ${profile.full_name}`}
              title={link.label}
            >
              <LinkIcon kind={link.key} />
            </a>
          ))}
        </div>
      ) : null}
      {isOwn && links.length < 3 ? (
        <p className={styles.note}>
          <Link to="/profile/edit">Add your LinkedIn, GitHub or portfolio</Link>
        </p>
      ) : null}
    </ProfileCard>
  )
}

export default ConnectCard
