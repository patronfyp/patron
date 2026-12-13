import { ReadOutlined } from '@ant-design/icons'

import capIcon from '@/assets/icons/cap-12.svg'
import clockIcon from '@/assets/icons/clock-12.svg'

import { matchingEntry, period } from '../lib/portfolio'
import { shortUniversity } from '../lib/profileView'

import styles from './ExperienceCard.module.css'
import ExperienceRow, { VerifiedChip } from './ExperienceRow'
import ProfileCard from './ProfileCard'

/** The degree over its university, then anything else studied on the CV. */
function EducationCard({ profile, entries = [] }) {
  const short = shortUniversity(profile.university)
  const main = profile.university ? matchingEntry(entries, profile.university) : null
  const others = entries.filter((entry) => entry !== main)

  return (
    <ProfileCard id="education" title="Education" icon={<ReadOutlined />} tight>
      {profile.university || others.length ? (
        <ul className={styles.rows}>
          {profile.university ? (
            <ExperienceRow
              logo={short}
              title={profile.degree || profile.university}
              detail={[short, profile.graduation_year].filter(Boolean).join(' · ')}
              dates={main?.start ? period(main) : null}
              chip={
                <VerifiedChip
                  verified={profile.university_verified}
                  tone="alum"
                  icon={capIcon}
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
              detail={entry.title ? entry.organisation : null}
              dates={period(entry)}
            />
          ))}
        </ul>
      ) : (
        <p className={styles.empty}>No education added yet.</p>
      )}
    </ProfileCard>
  )
}

export default EducationCard
