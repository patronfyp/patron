import { useEffect, useState } from 'react'

import { Input } from 'antd'

import searchIcon from '@/assets/icons/search-16.svg'
// Deep imports, not the barrel: @/features/jobs re-exports JobDetailPage,
// which imports this feature's own barrel (for RecommendSomeoneModal) -
// importing the jobs barrel here would be a cycle.
// eslint-disable-next-line no-restricted-imports
import { useJobSearch } from '@/features/jobs/hooks/useBoard'
// eslint-disable-next-line no-restricted-imports
import { workModeLabel } from '@/features/jobs/lib/jobOptions'
import Icon from '@/shared/components/Icon/Icon'

import styles from './JobPicker.module.css'

const SEARCH_DELAY_MS = 300

/**
 * Pick an open job to recommend someone for - only an open job can take a
 * recommendation (the backend rejects anything else, 404).
 *
 * @param {object} props
 * @param {(job: import('@/features/jobs/api/board.api').BoardJob) => void} props.onPick
 */
function JobPicker({ onPick }) {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  const { data, isPending, isError } = useJobSearch({ q: query || undefined })
  const items = data?.pages?.[0]?.items ?? []

  let body = null
  if (isPending) {
    body = <p className={styles.hint}>Loading open jobs…</p>
  } else if (isError) {
    body = <p className={styles.hint}>Couldn’t load jobs. Please try again.</p>
  } else if (items.length === 0) {
    body = (
      <p className={styles.hint}>
        {query ? `No open job matches “${query}”.` : 'No open jobs right now.'}
      </p>
    )
  } else {
    body = (
      <ul className={styles.list} role="listbox" aria-label="Open jobs">
        {items.map((job) => (
          <li key={job.id}>
            <button type="button" className={styles.row} onClick={() => onPick(job)}>
              <span className={styles.text}>
                <span className={styles.name}>{job.title}</span>
                <span className={styles.subline}>
                  {[job.company.name, job.location, workModeLabel(job.work_mode)]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    )
  }

  return (
    <div className={styles.picker}>
      <Input
        prefix={<Icon src={searchIcon} className={styles.searchIcon} />}
        placeholder="Search open jobs"
        aria-label="Search open jobs"
        value={text}
        onChange={(event) => setText(event.target.value)}
        allowClear
      />
      <div className={styles.results}>{body}</div>
    </div>
  )
}

export default JobPicker
