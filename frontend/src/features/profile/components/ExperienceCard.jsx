import checkCircleIcon from '@/assets/icons/check-circle-12.svg'
import clockIcon from '@/assets/icons/clock-12.svg'

import styles from './ExperienceCard.module.css'
import ExperienceRow, { VerifiedChip } from './ExperienceRow'
import ProfileCard from './ProfileCard'

/**
 * Figma Experience (14:239): the job, its title over its company. Education has
 * its own card. The API holds one job, with no dates yet (#99).
 */
function ExperienceCard({ profile }) {
  return (
    <ProfileCard title="Experience" tight>
      {profile.employer_name ? (
        <ul className={styles.rows}>
          <ExperienceRow
            logo={profile.employer_name}
            title={profile.job_title || profile.employer_name}
            detail={profile.job_title ? profile.employer_name : null}
            chip={
              <VerifiedChip
                verified={profile.employer_verified}
                tone="success"
                icon={checkCircleIcon}
                pendingIcon={clockIcon}
              />
            }
          />
        </ul>
      ) : (
        <p className={styles.empty}>No work experience added yet.</p>
      )}
    </ProfileCard>
  )
}

export default ExperienceCard
