import { Link } from 'react-router-dom'

import arrowRightIcon from '@/assets/icons/arrow-right-14.svg'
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
 * Card / Job (Figma 7:1034) with real data only. Left out until its engine
 * exists: the referrer lines under the divider (#132); the footer shows when
 * it was posted instead. The Match pill (#158) only shows when the backend
 * has something honest to say - never for a recruiter or a skill-less profile.
 *
 * @param {{ job: import('../api/board.api').BoardJob }} props
 */
function JobCard({ job }) {
  const facts = [
    { icon: briefcaseIcon, text: jobTypeLabel(job.job_type) },
    { icon: cashIcon, text: salaryText(job) },
    { icon: clockIcon, text: jobLevelLabel(job.level) },
  ].filter((fact) => fact.text)
  const extraSkills = job.skills.length - SKILLS_SHOWN

  return (
    <article className={styles.card}>
      <div className={styles.head}>
        <CompanyLogo company={job.company} />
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
        {typeof job.match === 'number' ? <MatchPill score={job.match} /> : null}
        <SaveButton job={job} />
      </div>

      {facts.length ? (
        <ul className={styles.facts}>
          {facts.map((fact) => (
            <li key={fact.icon} className={styles.fact}>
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

      <div className={styles.divider} />

      <div className={styles.footer}>
        {/* Open on the board; a saved job may since have closed. */}
        {job.status === 'open' ? (
          <span className={styles.posted}>{postedText(job.published_at)}</span>
        ) : (
          <JobStatusChip status={job.status} />
        )}
        <Link to={`/jobs/${job.id}`} className={styles.view} tabIndex={-1} aria-hidden="true">
          View Opportunity
          <Icon src={arrowRightIcon} size={14} />
        </Link>
      </div>
    </article>
  )
}

export default JobCard
