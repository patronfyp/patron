import { useState } from 'react'

import { Alert, Button, Segmented } from 'antd'
import { useNavigate, useSearchParams } from 'react-router-dom'

import plusIcon from '@/assets/icons/plus-12.svg'
import { useMyCompany } from '@/features/companies'
import Icon from '@/shared/components/Icon/Icon'

import JobsTable from '../components/JobsTable'
import OpenJobDialog from '../components/OpenJobDialog'
import { useCompanyJobs } from '../hooks/useJobs'
import { JOB_STATUSES } from '../lib/jobOptions'

import styles from './CompanyJobsPage.module.css'

const FILTERS = [{ value: 'all', label: 'All' }, ...JOB_STATUSES]
const STATUS_VALUES = JOB_STATUSES.map((status) => status.value)
// Interviewers read; everyone else on the team changes jobs (backend _WRITERS).
const READ_ONLY_ROLES = ['interviewer']

function Message({ children }) {
  return <p className={styles.message}>{children}</p>
}

/** The table for one status filter, a page at a time. */
function JobsList({ status, canEdit, onOpen }) {
  const { data, isPending, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } =
    useCompanyJobs(status)

  if (isPending) return <Message>Loading your jobs…</Message>
  if (isError) {
    return (
      <Alert
        type="error"
        showIcon
        title="Could not load your jobs."
        action={<Button onClick={() => refetch()}>Retry</Button>}
      />
    )
  }

  const jobs = data.pages.flatMap((page) => page.items)
  if (jobs.length === 0) {
    const label = JOB_STATUSES.find((item) => item.value === status)?.label.toLowerCase()
    return (
      <Message>
        {status
          ? `No ${label} jobs.`
          : canEdit
            ? 'No jobs yet. Post your first one to start getting referrals.'
            : 'Your company has no jobs yet.'}
      </Message>
    )
  }

  return (
    <>
      <div className={styles.scroll}>
        <JobsTable jobs={jobs} canEdit={canEdit} onOpen={onOpen} />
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
 * `/company/jobs` - the company's jobs (#131, Modules 4.1 and 4.10). No
 * Figma frame of its own; the table follows Recruiter · Overview (15:2).
 * Interviewers see the same list without actions.
 */
function CompanyJobsPage() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const status = STATUS_VALUES.includes(searchParams.get('status'))
    ? searchParams.get('status')
    : undefined
  const [opening, setOpening] = useState(null)
  const { data: company, isPending } = useMyCompany()

  if (isPending) return <div className={styles.page} />
  if (!company) {
    return (
      <div className={styles.page}>
        <Message>Join or create your company to post jobs.</Message>
      </div>
    )
  }

  const canEdit = !READ_ONLY_ROLES.includes(company.my_role)
  const selectStatus = (value) =>
    setSearchParams(value === 'all' ? {} : { status: value }, { replace: true })

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <Segmented
          value={status ?? 'all'}
          onChange={selectStatus}
          options={FILTERS.map(({ value, label }) => ({ value, label }))}
        />
        {canEdit ? (
          <Button
            type="primary"
            icon={<Icon src={plusIcon} size={12} />}
            onClick={() => navigate('/company/jobs/new')}
          >
            Post a job
          </Button>
        ) : null}
      </div>

      {canEdit ? null : (
        <Alert type="info" showIcon title="Interviewers can see the jobs but not change them." />
      )}

      <section className={styles.card}>
        <JobsList status={status} canEdit={canEdit} onOpen={setOpening} />
      </section>

      <OpenJobDialog job={opening} onClose={() => setOpening(null)} />
    </div>
  )
}

export default CompanyJobsPage
