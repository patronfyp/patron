import { Link } from 'react-router-dom'

import { useProfileTrust } from '../hooks/usePublicProfile'

import ProfileCard from './ProfileCard'
import ProfileChip from './ProfileChip'
import styles from './Trust.module.css'

const ROLES = {
  backend_engineer: 'Backend Engineer',
  full_stack_engineer: 'Full-stack Engineer',
  platform_devops: 'Platform / DevOps',
  data_engineer: 'Data Engineer',
  frontend_engineer: 'Frontend Engineer',
}
// What to search the board for: a job's title rarely repeats the whole role.
const SEARCH = {
  backend_engineer: 'Backend',
  full_stack_engineer: 'Full-Stack',
  platform_devops: 'DevOps',
  data_engineer: 'Data',
  frontend_engineer: 'Frontend',
}
const MODES = { on_site: 'On-site', hybrid: 'Hybrid', remote: 'Remote' }

const month = (value) =>
  new Date(value).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })

/** What the person is looking for (#262). The server decides who may see it. */
function OpenToCard({ userId }) {
  const { data } = useProfileTrust(userId)
  const open = data?.open_to
  if (!open) return null

  const where = [MODES[open.work_mode], ...open.preferred_locations].filter(Boolean)

  return (
    <ProfileCard title="Open to" column="side">
      {open.desired_roles.length ? (
        <div className={styles.chips}>
          {open.desired_roles.map((role) => (
            <Link
              key={role}
              to={`/jobs?q=${encodeURIComponent(SEARCH[role] ?? role)}`}
              className={styles.chipLink}
              title="See these jobs"
            >
              <ProfileChip tone="accent">{ROLES[role] ?? role}</ProfileChip>
            </Link>
          ))}
        </div>
      ) : null}
      {where.length ? <p className={styles.hint}>{where.join(' · ')}</p> : null}
      {open.available_from ? (
        <p className={styles.hint}>Available from {month(open.available_from)}</p>
      ) : null}
    </ProfileCard>
  )
}

export default OpenToCard
