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
// One shared empty list: `?? []` would make a new array on every render while
// there is no data, and the highlight reset below compares lists by identity,
// so it would re-render without end (typing while loading, or after an error).
const NO_ITEMS = []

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
  const [active, setActive] = useState(0)

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  const { data, isPending, isError } = useJobSearch({ q: query || undefined })
  const items = data?.pages?.[0]?.items ?? NO_ITEMS

  // The highlight belongs to one list of results: a new search starts at
  // the top, and it never points past the end of a shorter list.
  const [highlightFor, setHighlightFor] = useState(items)
  if (highlightFor !== items) {
    setHighlightFor(items)
    setActive(0)
  }

  const onKeyDown = (event) => {
    if (items.length === 0) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((index) => (index + 1) % items.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((index) => (index - 1 + items.length) % items.length)
    } else if (event.key === 'Enter') {
      event.preventDefault()
      onPick(items[active])
    }
  }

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
        {items.map((job, index) => (
          <li key={job.id} role="option" aria-selected={index === active}>
            <button
              type="button"
              className={index === active ? `${styles.row} ${styles.active}` : styles.row}
              onMouseEnter={() => setActive(index)}
              onClick={() => onPick(job)}
            >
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
        onKeyDown={onKeyDown}
        allowClear
      />
      <div className={styles.results}>{body}</div>
    </div>
  )
}

export default JobPicker
