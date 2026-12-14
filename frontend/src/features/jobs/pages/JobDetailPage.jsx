import { useState } from 'react'

import { Alert, App, Button, Flex, Spin } from 'antd'
import { Link, useNavigate, useParams } from 'react-router-dom'

import briefcaseIcon from '@/assets/icons/briefcase-14.svg'
import cashIcon from '@/assets/icons/cash-14.svg'
import clockIcon from '@/assets/icons/clock-14.svg'
import dotIcon from '@/assets/icons/dot-6.svg'
import shareIcon from '@/assets/icons/share-16.svg'
import { useAuthStore } from '@/features/auth'
import {
  AskRecommendationModal,
  RecommendSomeoneModal,
  ReferralCard,
} from '@/features/recommendations'
import Icon from '@/shared/components/Icon/Icon'

import CompanyLogo from '../components/CompanyLogo'
import JobStatusChip from '../components/JobStatusChip'
import MatchInsightCard from '../components/MatchInsightCard'
import MatchRing from '../components/MatchRing'
import SaveButton from '../components/SaveButton'
import { useBoardJob } from '../hooks/useBoard'
import {
  jobLevelLabel,
  jobTypeLabel,
  postedText,
  salaryText,
  workModeLabel,
} from '../lib/jobOptions'

import styles from './JobDetailPage.module.css'

/** Copies the page's address, for sharing the job. */
function ShareButton() {
  const { message } = App.useApp()
  const share = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      message.success('Link copied.')
    } catch {
      message.error('Could not copy the link.')
    }
  }
  return (
    <Button
      icon={<Icon src={shareIcon} size={16} />}
      onClick={share}
      aria-label="Copy link to this job"
    />
  )
}

/**
 * `/jobs/:jobId` - one job (#132). A dark header like the jobs board's, then
 * the posting with the side cards. Real data only. The Match Ring
 * and AI Insight card (#158) only show when the backend has a real score;
 * "Who can refer you" (#203) only while the job is open. Its Team tab has no
 * data behind it yet.
 */
function JobDetailPage() {
  const { jobId } = useParams()
  const navigate = useNavigate()
  const { data: job, isPending, isError, error, refetch } = useBoardJob(jobId)
  const isCandidate = useAuthStore((state) => state.user?.roles?.includes('candidate') ?? false)
  const [asking, setAsking] = useState(false)
  const [recommending, setRecommending] = useState(false)

  if (isPending) {
    return (
      <Flex justify="center" style={{ padding: 80 }}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (isError) {
    const missing = error?.response?.status === 404
    return (
      <div className={styles.page}>
        {missing ? (
          <div className={styles.gone}>
            <p className={styles.goneText}>This job isn’t open any more, or never was.</p>
            <Button type="primary" onClick={() => navigate('/jobs')}>
              Browse open jobs
            </Button>
          </div>
        ) : (
          <Alert
            type="error"
            showIcon
            title="Could not load this job."
            action={<Button onClick={() => refetch()}>Retry</Button>}
          />
        )}
      </div>
    )
  }

  const isOpen = job.status === 'open'
  const facts = [
    { icon: briefcaseIcon, text: jobTypeLabel(job.job_type) },
    { icon: cashIcon, text: salaryText(job) && `${salaryText(job)} / month` },
    { icon: clockIcon, text: jobLevelLabel(job.level) },
  ].filter((fact) => fact.text)
  const subline = [
    job.company.name,
    job.location,
    workModeLabel(job.work_mode),
    isOpen ? postedText(job.published_at) : null,
  ]
    .filter(Boolean)
    .join(' · ')

  return (
    <div className={styles.page}>
      <section className={styles.header}>
        <CompanyLogo company={job.company} size="lg" />
        {typeof job.match === 'number' ? (
          <span className={styles.match}>
            <MatchRing score={job.match} />
          </span>
        ) : null}
        <div className={styles.headline}>
          <div className={styles.titleRow}>
            <h1 className={styles.title}>{job.title}</h1>
            {isOpen ? (
              <span className={styles.hiring}>
                <img src={dotIcon} alt="" width={6} height={6} />
                Actively hiring
              </span>
            ) : (
              <JobStatusChip status={job.status} />
            )}
          </div>
          <p className={styles.subline}>{subline}</p>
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
        </div>
        <div className={styles.actions}>
          <ShareButton />
          <SaveButton job={job} variant="button" />
          {isCandidate && isOpen ? (
            <Button type="primary" onClick={() => setAsking(true)}>
              Ask for a recommendation
            </Button>
          ) : null}
          {isOpen ? <Button onClick={() => setRecommending(true)}>Recommend someone</Button> : null}
        </div>
      </section>

      {isCandidate ? (
        <AskRecommendationModal open={asking} onClose={() => setAsking(false)} job={job} />
      ) : null}
      <RecommendSomeoneModal open={recommending} onClose={() => setRecommending(false)} job={job} />

      {isOpen ? null : (
        <Alert
          type="warning"
          showIcon
          title={
            job.status === 'draft'
              ? 'This job is a draft. Only your team can see it.'
              : 'This job is no longer taking candidates.'
          }
        />
      )}

      <div className={styles.columns}>
        <article className={styles.card}>
          <section className={styles.section}>
            <h2 className={styles.sectionTitle}>About the role</h2>
            <p className={styles.text}>{job.description ?? 'No description yet.'}</p>
          </section>
          {job.requirements ? (
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Requirements</h2>
              <p className={styles.text}>{job.requirements}</p>
            </section>
          ) : null}
          {job.skills.length ? (
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Skills</h2>
              <ul className={styles.skills}>
                {job.skills.map((skill) => (
                  <li key={skill} className={styles.skill}>
                    {skill}
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </article>

        <aside className={styles.side} aria-label="Company">
          {typeof job.match === 'number' ? <MatchInsightCard key={job.id} jobId={job.id} /> : null}
          {isOpen ? <ReferralCard key={job.id} job={job} isCandidate={isCandidate} /> : null}
          <div className={styles.card}>
            <div className={styles.company}>
              <CompanyLogo company={job.company} />
              <div className={styles.companyNames}>
                <h2 className={styles.companyName}>
                  <Link to={`/companies/${job.company.id}`} className={styles.companyLink}>
                    {job.company.name}
                  </Link>
                </h2>
                <a
                  className={styles.domain}
                  href={`https://${job.company.domain}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {job.company.domain}
                </a>
              </div>
            </div>
            <p className={styles.verified}>Verified by its email domain.</p>
            <Link to={`/companies/${job.company.id}`} className={styles.more}>
              See {job.company.name} and its open roles
            </Link>
          </div>
        </aside>
      </div>
    </div>
  )
}

export default JobDetailPage
