import { App, Button, Dropdown } from 'antd'
import { Link, useNavigate } from 'react-router-dom'

import dotsIcon from '@/assets/icons/dots-18.svg'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import { useCloseJob, useDeleteJob } from '../hooks/useJobs'
import { formatJobDate, jobKind, jobSummary } from '../lib/jobOptions'

import styles from './JobsTable.module.css'
import JobStatusChip from './JobStatusChip'

/** What a writer can do with a job in each status (ADR 0025). */
function actionsFor(status) {
  return {
    draft: ['edit', 'publish', 'delete'],
    open: ['edit', 'close'],
    expired: ['edit', 'reopen', 'close'],
    closed: ['edit', 'reopen'],
  }[status]
}

const ACTION_LABELS = {
  edit: 'Edit',
  publish: 'Publish',
  reopen: 'Reopen',
  close: 'Close',
  delete: 'Delete draft',
}

/**
 * The row's "⋯" menu. Close and Delete ask first; Publish and Reopen open
 * the caller's dialog, which asks for how long.
 */
function RowActions({ job, onOpen }) {
  const { modal, message } = App.useApp()
  const navigate = useNavigate()
  const closeJob = useCloseJob()
  const deleteJob = useDeleteJob()

  const fail = (fallback) => (error) => message.error(getApiErrorMessage(error, fallback))

  const confirmClose = () =>
    modal.confirm({
      title: 'Close this job?',
      content: `“${job.title}” comes off the jobs board. You can reopen it later.`,
      okText: 'Close job',
      onOk: () =>
        closeJob
          .mutateAsync(job.id)
          .then(() => message.success(`“${job.title}” is closed.`))
          .catch(fail('Could not close this job. Please try again.')),
    })

  const confirmDelete = () =>
    modal.confirm({
      title: 'Delete this draft?',
      content: `“${job.title}” is deleted for good.`,
      okText: 'Delete',
      okButtonProps: { danger: true },
      onOk: () =>
        deleteJob
          .mutateAsync(job.id)
          .then(() => message.success('Draft deleted.'))
          .catch(fail('Could not delete this draft. Please try again.')),
    })

  const menu = {
    items: actionsFor(job.status).map((key) => ({
      key,
      label: ACTION_LABELS[key],
      danger: key === 'delete',
    })),
    onClick: ({ key }) => {
      if (key === 'edit') navigate(`/company/jobs/${job.id}/edit`)
      if (key === 'publish' || key === 'reopen') onOpen(job)
      if (key === 'close') confirmClose()
      if (key === 'delete') confirmDelete()
    },
  }

  return (
    <Dropdown menu={menu} trigger={['click']} placement="bottomRight">
      <Button
        type="text"
        size="small"
        aria-label={`Actions for ${job.title}`}
        icon={<Icon src={dotsIcon} size={18} />}
      />
    </Dropdown>
  )
}

/**
 * The company's jobs as a table, styled like Figma's "Top referred
 * candidates" (Recruiter · Overview, 15:329): a tinted uppercase header,
 * then hairline-separated rows.
 *
 * @param {object} props
 * @param {import('../api/jobs.api').Job[]} props.jobs
 * @param {boolean} props.canEdit - false for interviewers: no actions column
 * @param {(job: import('../api/jobs.api').Job) => void} props.onOpen - publish or reopen
 */
function JobsTable({ jobs, canEdit, onOpen }) {
  return (
    <table className={styles.table}>
      <thead>
        <tr className={styles.head}>
          <th scope="col">Job</th>
          <th scope="col">Status</th>
          <th scope="col">Openings</th>
          <th scope="col">Published</th>
          <th scope="col">Closes</th>
          {canEdit ? (
            <th scope="col">
              <span className={styles.srOnly}>Actions</span>
            </th>
          ) : null}
        </tr>
      </thead>
      <tbody>
        {jobs.map((job) => (
          <tr key={job.id} className={styles.row}>
            <td>
              {canEdit ? (
                <Link to={`/company/jobs/${job.id}/edit`} className={styles.title}>
                  {job.title}
                </Link>
              ) : (
                <span className={styles.title}>{job.title}</span>
              )}
              <span className={styles.summary}>
                {[jobSummary(job), jobKind(job)].filter(Boolean).join(' · ')}
              </span>
            </td>
            <td>
              <JobStatusChip status={job.status} />
            </td>
            <td className={styles.cell}>{job.openings}</td>
            <td className={styles.cell}>{formatJobDate(job.published_at) ?? '—'}</td>
            <td className={styles.cell}>
              {job.status === 'closed'
                ? formatJobDate(job.closed_at)
                : (formatJobDate(job.expires_at) ?? '—')}
            </td>
            {canEdit ? (
              <td className={styles.actions}>
                <RowActions job={job} onOpen={onOpen} />
              </td>
            ) : null}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default JobsTable
