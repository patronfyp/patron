import styles from './ProfileCard.module.css'

/**
 * A titled white card (Figma Card on Candidate · Profile, 14:2).
 *
 * @param {object} props
 * @param {string} props.title
 * @param {string} [props.id] - to scroll to it
 * @param {React.ReactNode} [props.icon] - before the title
 * @param {React.ReactNode} [props.extra] - at the title's right: a menu or "View all"
 * @param {'main' | 'side'} [props.column] - the wide left column (radius 14, hairline shadow) or the 340px right one (radius 16)
 * @param {boolean} [props.tight] - no gap under the title: Experience, whose rows pad themselves
 */
function ProfileCard({ id, title, icon, extra, column = 'main', tight = false, children }) {
  return (
    <section id={id} className={`${styles.card} ${styles[column]} ${tight ? styles.tight : ''}`}>
      <div className={styles.head}>
        {icon ? (
          <span className={styles.icon} aria-hidden="true">
            {icon}
          </span>
        ) : null}
        <h2 className={styles.title}>{title}</h2>
        {extra ? <span className={styles.extra}>{extra}</span> : null}
      </div>
      {children}
    </section>
  )
}

export default ProfileCard
