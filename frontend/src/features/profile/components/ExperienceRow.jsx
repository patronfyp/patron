import styles from './ExperienceCard.module.css'
import ProfileChip from './ProfileChip'

/** One row of the Experience or Education card (Figma 14:209). */
function ExperienceRow({ logo, title, detail, chip, dates, bullets }) {
  return (
    <li className={styles.row}>
      <span className={styles.logo} aria-hidden="true">
        {(logo || title)[0].toUpperCase()}
      </span>
      <div className={styles.body}>
        <div className={styles.titleRow}>
          <h3 className={styles.title}>{title}</h3>
          {chip}
          {dates ? <span className={styles.dates}>{dates}</span> : null}
        </div>
        {detail ? <p className={styles.detail}>{detail}</p> : null}
        {bullets?.length ? (
          <ul className={styles.bullets}>
            {bullets.map((bullet) => (
              <li key={bullet}>{bullet}</li>
            ))}
          </ul>
        ) : null}
      </div>
    </li>
  )
}

/** "Verified" in the tier's own colour, or "Not verified". */
export function VerifiedChip({ verified, tone, icon, pendingIcon }) {
  return verified ? (
    <ProfileChip tone={tone} icon={icon}>
      Verified
    </ProfileChip>
  ) : (
    <ProfileChip tone="warning" icon={pendingIcon}>
      Not verified
    </ProfileChip>
  )
}

export default ExperienceRow
