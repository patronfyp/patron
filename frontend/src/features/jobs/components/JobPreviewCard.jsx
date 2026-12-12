import { jobLevelLabel, jobTypeLabel, salaryText, workModeLabel } from '../lib/jobOptions'

import CompanyLogo from './CompanyLogo'
import styles from './JobPreviewCard.module.css'

/**
 * How this job will look on the job page (JobDetailPage), from the values
 * still in the editor - the review step's "live preview" (#226).
 *
 * @param {object} props
 * @param {object} props.values - the form's current values
 * @param {{ name: string, logo_url: string | null }} props.company
 */
function JobPreviewCard({ values, company }) {
  const facts = [
    jobTypeLabel(values.job_type),
    salaryText(values) && `${salaryText(values)} / month`,
    jobLevelLabel(values.level),
  ].filter(Boolean)
  const subline = [company.name, values.location, workModeLabel(values.work_mode)]
    .filter(Boolean)
    .join(' · ')
  const skills = values.skills ?? []

  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <CompanyLogo company={company} />
        <div className={styles.headline}>
          <div className={styles.titleRow}>
            <h2 className={styles.title}>{values.title?.trim() || 'Untitled role'}</h2>
          </div>
          <p className={styles.subline}>{subline}</p>
          {facts.length ? (
            <ul className={styles.facts}>
              {facts.map((fact) => (
                <li key={fact} className={styles.fact}>
                  {fact}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>

      <div className={styles.section}>
        <h3 className={styles.sectionTitle}>About the role</h3>
        <p className={styles.text}>{values.description?.trim() || 'No description yet.'}</p>
      </div>

      {values.requirements?.trim() ? (
        <div className={styles.section}>
          <h3 className={styles.sectionTitle}>Requirements</h3>
          <p className={styles.text}>{values.requirements}</p>
        </div>
      ) : null}

      {skills.length ? (
        <div className={styles.section}>
          <h3 className={styles.sectionTitle}>Skills</h3>
          <ul className={styles.skills}>
            {skills.map((skill) => (
              <li key={skill} className={styles.skill}>
                {skill}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

export default JobPreviewCard
