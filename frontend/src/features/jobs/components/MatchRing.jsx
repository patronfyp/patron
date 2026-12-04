import styles from './MatchRing.module.css'

// A 56px ring with a 5px stroke, same proportions as the profile-strength
// ring it reuses the gradient/colour from (onboarding's AllSetPage, 65:790).
const SIZE = 56
const STROKE = 5
const RADIUS = (SIZE - STROKE) / 2
const LENGTH = 2 * Math.PI * RADIUS

/**
 * The AI Match Ring (Figma 7:184): the score, as a progress ring.
 *
 * @param {{ score: number }} props
 */
function MatchRing({ score }) {
  return (
    <span className={styles.ring} role="img" aria-label={`${score}% match`}>
      <svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`} aria-hidden="true">
        <circle className={styles.track} cx={SIZE / 2} cy={SIZE / 2} r={RADIUS} />
        <circle
          className={styles.progress}
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={RADIUS}
          strokeDasharray={LENGTH}
          strokeDashoffset={LENGTH * (1 - score / 100)}
        />
      </svg>
      <span className={styles.label}>{score}%</span>
    </span>
  )
}

export default MatchRing
