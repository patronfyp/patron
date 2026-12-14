import { ShopOutlined } from '@ant-design/icons'
import { Link } from 'react-router-dom'

import { useProfile } from '@/features/onboarding'

import { useProfileTrust } from '../hooks/usePublicProfile'

import { EditMenu } from './CardActions'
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

const availability = (value) =>
  new Date(value) <= new Date()
    ? 'Immediately'
    : `From ${new Date(value).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}`

function Fact({ label, children }) {
  return (
    <div className={styles.fact}>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

/** Salary is private: read from my own profile, never from the public one. */
function ExpectedSalary() {
  const { data } = useProfile()
  const amounts = [data?.salary_min, data?.salary_max].filter(Boolean)
  if (!amounts.length) return null

  const range = [...new Set(amounts)].map((amount) => `${Math.round(amount / 1000)}k`).join(' – ')
  return (
    <Fact label="Expected salary">
      PKR {range} <span className={styles.private}>only you see this</span>
    </Fact>
  )
}

/** What the person is looking for (#262). The server decides who may see it. */
function OpenToCard({ userId, isOwn = false }) {
  const { data } = useProfileTrust(userId)
  const open = data?.open_to
  if (!open) return null

  return (
    <ProfileCard
      id="open-to"
      title="Open to"
      icon={<ShopOutlined />}
      column="side"
      extra={
        isOwn ? (
          <EditMenu
            name="Open to"
            links={[{ to: '/profile/edit#edit-preferences', label: 'Edit preferences' }]}
          />
        ) : null
      }
    >
      {open.desired_roles.length ? (
        <div className={styles.chips}>
          {open.desired_roles.map((role) => (
            <Link
              key={role}
              to={`/jobs?q=${encodeURIComponent(SEARCH[role] ?? role)}`}
              className={styles.chipLink}
              title="See these jobs"
            >
              <ProfileChip tone="success" large>
                {ROLES[role] ?? role}
              </ProfileChip>
            </Link>
          ))}
        </div>
      ) : null}
      <dl className={styles.facts}>
        {open.work_mode ? <Fact label="Work mode">{MODES[open.work_mode]}</Fact> : null}
        {open.preferred_locations.length ? (
          <Fact label="Preferred locations">{open.preferred_locations.join(', ')}</Fact>
        ) : null}
        {isOwn ? <ExpectedSalary /> : null}
        {open.available_from ? (
          <Fact label="Availability">{availability(open.available_from)}</Fact>
        ) : null}
      </dl>
    </ProfileCard>
  )
}

export default OpenToCard
