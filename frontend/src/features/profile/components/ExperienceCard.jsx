import { SolutionOutlined } from '@ant-design/icons'

import checkCircleIcon from '@/assets/icons/check-circle-12.svg'
import clockIcon from '@/assets/icons/clock-12.svg'

import { matchingEntry, period } from '../lib/portfolio'

import { AddPrompt, EditMenu } from './CardActions'
import styles from './ExperienceCard.module.css'
import ExperienceRow, { VerifiedChip } from './ExperienceRow'
import ProfileCard from './ProfileCard'

/**
 * Figma Experience (14:239): the current job from the profile, then the jobs on
 * the CV when its owner shows them. Education has its own card.
 */
function ExperienceCard({ profile, entries = [], isOwn = false }) {
  const current = profile.employer_name ? matchingEntry(entries, profile.employer_name) : null
  const others = entries.filter((entry) => entry !== current)

  return (
    <ProfileCard
      id="experience"
      title="Experience"
      icon={<SolutionOutlined />}
      extra={
        isOwn ? (
          <EditMenu name="Experience" links={[{ to: '/cvs', label: 'Edit in CV Builder' }]} />
        ) : null
      }
      tight
    >
      {profile.employer_name || others.length ? (
        <ul className={styles.rows}>
          {profile.employer_name ? (
            <ExperienceRow
              logo={profile.employer_name}
              title={profile.job_title || profile.employer_name}
              detail={profile.job_title ? profile.employer_name : null}
              dates={current ? period(current) : null}
              bullets={current?.bullets}
              chip={
                <VerifiedChip
                  verified={profile.employer_verified}
                  tone="success"
                  icon={checkCircleIcon}
                  pendingIcon={clockIcon}
                />
              }
            />
          ) : null}
          {others.map((entry) => (
            <ExperienceRow
              key={`${entry.title}-${entry.organisation}-${entry.start}`}
              logo={entry.organisation}
              title={entry.title || entry.organisation}
              detail={[entry.title ? entry.organisation : '', entry.location]
                .filter(Boolean)
                .join(' · ')}
              dates={period(entry)}
              bullets={entry.bullets}
            />
          ))}
        </ul>
      ) : isOwn ? (
        <AddPrompt>No work experience added yet.</AddPrompt>
      ) : (
        <p className={styles.empty}>No work experience added yet.</p>
      )}
    </ProfileCard>
  )
}

export default ExperienceCard
