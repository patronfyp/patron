import capIcon from '@/assets/icons/cap-12.svg'
import clockIcon from '@/assets/icons/clock-12.svg'

import { shortUniversity } from '../lib/profileView'

import styles from './ExperienceCard.module.css'
import ExperienceRow, { VerifiedChip } from './ExperienceRow'
import ProfileCard from './ProfileCard'

/** The degree over its university, in the Experience card's row shape. */
function EducationCard({ profile }) {
  const short = shortUniversity(profile.university)

  return (
    <ProfileCard title="Education" tight>
      {profile.university ? (
        <ul className={styles.rows}>
          <ExperienceRow
            logo={short}
            title={profile.degree || profile.university}
            detail={[short, profile.graduation_year].filter(Boolean).join(' · ')}
            chip={
              <VerifiedChip
                verified={profile.university_verified}
                tone="alum"
                icon={capIcon}
                pendingIcon={clockIcon}
              />
            }
          />
        </ul>
      ) : (
        <p className={styles.empty}>No education added yet.</p>
      )}
    </ProfileCard>
  )
}

export default EducationCard
