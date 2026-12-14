import { Link } from 'react-router-dom'

import briefcaseIcon from '@/assets/icons/briefcase-14.svg'
import cashIcon from '@/assets/icons/cash-14.svg'
import clockIcon from '@/assets/icons/clock-14.svg'
import Icon from '@/shared/components/Icon/Icon'

import {
  jobLevelLabel,
  jobTypeLabel,
  postedText,
  salaryText,
  workModeLabel,
} from '../lib/jobOptions'

import CompanyLogo from './CompanyLogo'
import styles from './JobCard.module.css'
import JobStatusChip from './JobStatusChip'
import MatchPill from './MatchPill'
import SaveButton from './SaveButton'

// More than this and the card grows a row; the rest show as "+N".
const SKILLS_SHOWN = 4

/**
 * One job, with real data only. It lays itself out as a row when it has the
 * width and as a card when it doesn't. The whole card opens the job. The
 * referrer lines wait for their engine (#132). The Match pill (#158) only shows when the backend
 * has something honest to say - never for a recruiter or a skill-less profile.
 *
 * @param {{ job: import('../api/board.api').BoardJob }} props
 */
function JobCard({ job }) {
  const facts = [
    { icon: cashIcon, text: salaryText(job), strong: true },
    { icon: briefcaseIcon, text: jobTypeLabel(job.job_type) },
    { icon: clockIcon, text: jobLevelLabel(job.level) },
  ].filter((fact) => fact.text)
  const extraSkills = job.skills.length - SKILLS_SHOWN

  return (
    <article className={styles.card}>
      <div className={styles.body}>
        <div className={styles.logo}>
          <CompanyLogo company={job.company} />
        </div>
        <div className={styles.names}>
          <h3 className={styles.title}>
            <Link to={`/jobs/${job.id}`} className={styles.titleLink}>
              {job.title}
            </Link>
          </h3>
          <p className={styles.subline}>
            <Link to={`/companies/${job.company.id}`} className={styles.companyLink}>
              {job.company.name}
            </Link>
            {` · ${job.location} · ${workModeLabel(job.work_mode)}`}
          </p>
        </div>
        <div className={styles.actions}>
          {typeof job.match === 'number' ? <MatchPill score={job.match} /> : null}
          <span className={styles.save}>
            <SaveButton job={job} />
          </span>
        </div>

        {facts.length ? (
          <ul className={styles.facts}>
            {facts.map((fact) => (
              <li
                key={fact.icon}
                className={fact.strong ? `${styles.fact} ${styles.strong}` : styles.fact}
              >
                <Icon src={fact.icon} size={14} />
                {fact.text}
              </li>
            ))}
          </ul>
        ) : null}

        {job.skills.length ? (
          <ul className={styles.skills} aria-label="Skills">
            {job.skills.slice(0, SKILLS_SHOWN).map((skill) => (
              <li key={skill} className={styles.skill}>
                {skill}
              </li>
            ))}
            {extraSkills > 0 ? <li className={styles.skill}>+{extraSkills}</li> : null}
          </ul>
        ) : null}

        <div className={styles.footer}>
          {/* Open on the board; a saved job may since have closed. */}
          {job.status === 'open' ? (
            <span className={styles.posted}>{postedText(job.published_at)}</span>
          ) : (
            <JobStatusChip status={job.status} />
          )}
        </div>
      </div>
    </article>
  )
}

export default JobCard
