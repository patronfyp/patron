import styles from './MatchPill.module.css'

/**
 * "82% match" (Figma AI Match pill, 7:184). Only ever shown when there's a
 * real score - never "0%", and never for a recruiter or a candidate with no
 * skills (the backend sends `null` then, #158).
 *
 * @param {{ score: number }} props
 */
function MatchPill({ score }) {
  return <span className={styles.pill}>{score}% match</span>
}

export default MatchPill
