import { Alert, Button, Flex, Spin } from 'antd'
import { useNavigate, useParams } from 'react-router-dom'

import { useMyCompany } from '@/features/companies'

import JobStatusChip from '../components/JobStatusChip'
import RecommendationCard from '../components/RecommendationCard'
import { useCompanyJob, useJobRecommendations } from '../hooks/useJobs'

import styles from './CompanyJobPage.module.css'

function Message({ children }) {
  return <p className={styles.message}>{children}</p>
}

/** The "Recommendations" section: loading, empty, error, or the list (5C.1). */
function Recommendations({ jobId, canEdit }) {
  const { data, isPending, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } =
    useJobRecommendations(jobId)

  if (isPending) return <Message>Loading recommendations…</Message>
  if (isError) {
    return (
      <Alert
        type="error"
        showIcon
        title="Could not load the recommendations."
        action={<Button onClick={() => refetch()}>Retry</Button>}
      />
    )
  }

  const items = data.pages.flatMap((page) => page.items)
  if (items.length === 0) return <Message>No recommendations yet.</Message>

  return (
    <>
      <div className={styles.list}>
        {items.map((recommendation) => (
          <RecommendationCard
            key={recommendation.id}
            recommendation={recommendation}
            jobId={jobId}
            canEdit={canEdit}
          />
        ))}
      </div>
      {hasNextPage ? (
        <div className={styles.more}>
          <Button onClick={() => fetchNextPage()} loading={isFetchingNextPage}>
            Load more
          </Button>
        </div>
      ) : null}
    </>
  )
}

/**
 * `/company/jobs/:jobId` - a job's overview: its status, and the
 * recommendations submitted for it (#147, #161). No Figma frame of its own;
 * the header follows Job Detail's, the card the Connection Card's.
 */
function CompanyJobPage() {
  const { jobId } = useParams()
  const navigate = useNavigate()
  const { data: company } = useMyCompany()
  const { data: job, isPending, isError, error, refetch } = useCompanyJob(jobId)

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
            <p className={styles.goneText}>Couldn’t find that job.</p>
            <Button type="primary" onClick={() => navigate('/company/jobs')}>
              Back to your company’s jobs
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

  const canEdit = company?.my_role !== 'interviewer'

  return (
    <div className={styles.page}>
      <section className={styles.header}>
        <div className={styles.titleRow}>
          <h1 className={styles.title}>{job.title}</h1>
          <JobStatusChip status={job.status} />
        </div>
        {canEdit ? (
          <Button type="primary" onClick={() => navigate(`/company/jobs/${jobId}/edit`)}>
            Edit job
          </Button>
        ) : null}
      </section>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>
          Recommendations{job.recommendation_count ? ` (${job.recommendation_count})` : ''}
        </h2>
        <Recommendations jobId={jobId} canEdit={canEdit} />
      </section>
    </div>
  )
}

export default CompanyJobPage
