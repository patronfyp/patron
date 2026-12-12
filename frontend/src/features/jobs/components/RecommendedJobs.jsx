import { Link } from 'react-router-dom'

import { useRecommendedJobs } from '../hooks/useBoard'

import JobCard from './JobCard'
import styles from './RecommendedJobs.module.css'

const SHOWN = 4

/**
 * "Recommended for you" on the home page (Module 10.7): the few open jobs that
 * list a skill on the candidate's profile, best match first. The ranking is
 * the match score (ADR 0029), not AI. A failed load shows nothing at all
 * rather than an error on the first screen.
 */
function RecommendedJobs() {
  const { data, isPending, isError } = useRecommendedJobs(SHOWN)

  if (isError) return null
  const jobs = data?.items ?? []

  return (
    <section className={styles.section} aria-label="Recommended for you">
      <div className={styles.head}>
        <h2 className={styles.title}>Recommended for you</h2>
        {jobs.length > 0 ? (
          <Link to="/jobs?view=for_you" className={styles.all}>
            See all
          </Link>
        ) : null}
      </div>

      {isPending ? <p className={styles.message}>Loading jobs…</p> : null}
      {!isPending && jobs.length === 0 ? (
        <p className={styles.message}>
          No open job lists a skill you have yet.{' '}
          <Link to="/profile/edit">Add skills to your profile</Link> to get matches.
        </p>
      ) : null}
      {jobs.length > 0 ? (
        <div className={styles.grid}>
          {jobs.map((job) => (
            <JobCard key={job.id} job={job} />
          ))}
        </div>
      ) : null}
    </section>
  )
}

export default RecommendedJobs
