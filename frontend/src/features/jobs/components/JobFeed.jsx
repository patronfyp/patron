import { Alert, Button } from 'antd'

import JobCard from './JobCard'
import styles from './JobFeed.module.css'

function Message({ children }) {
  return <p className={styles.message}>{children}</p>
}

/**
 * Job Cards for one infinite query, with a count and Load more, and the
 * loading, error and empty states. Used by the board, Saved and a company page.
 *
 * @param {object} props
 * @param {import('@tanstack/react-query').UseInfiniteQueryResult} props.query
 * @param {string} props.emptyText
 * @param {(total: number) => string} props.countText
 */
function JobFeed({ query, emptyText, countText }) {
  const { data, isPending, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } =
    query

  if (isPending) return <Message>Loading jobs…</Message>
  if (isError) {
    return (
      <Alert
        type="error"
        showIcon
        title="Could not load jobs."
        action={<Button onClick={() => refetch()}>Retry</Button>}
      />
    )
  }

  const jobs = data.pages.flatMap((page) => page.items)
  if (jobs.length === 0) return <Message>{emptyText}</Message>

  return (
    <>
      <p className={styles.count}>{countText(data.pages[0].total)}</p>
      <div className={styles.grid}>
        {jobs.map((job) => (
          <JobCard key={job.id} job={job} />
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

export default JobFeed
