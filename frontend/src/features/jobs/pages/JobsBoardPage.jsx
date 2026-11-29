import { useMemo, useRef, useState } from 'react'

import { Alert, Button, Input } from 'antd'
import { useSearchParams } from 'react-router-dom'

import bookmarkIcon from '@/assets/icons/bookmark-16.svg'
import searchIcon from '@/assets/icons/search-16.svg'
import xIcon from '@/assets/icons/x-12.svg'
import Icon from '@/shared/components/Icon/Icon'

import JobCard from '../components/JobCard'
import JobFilters, { TYPING_DELAY_MS } from '../components/JobFilters'
import { useJobSearch, useSavedJobs } from '../hooks/useBoard'
import {
  activeFilterChips,
  apiParams,
  filtersFromParams,
  paramsFromFilters,
} from '../lib/boardFilters'

import styles from './JobsBoardPage.module.css'

function Message({ children }) {
  return <p className={styles.message}>{children}</p>
}

/** The cards for one query, with Load more - shared by All jobs and Saved. */
function CardFeed({ query, emptyText, countText }) {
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

const openRoles = (total) => `${total} open ${total === 1 ? 'role' : 'roles'}`
const savedCount = (total) => `${total} saved`

function AllJobs({ filters }) {
  const params = useMemo(() => apiParams(filters), [filters])
  const query = useJobSearch(params)
  const filtered = Object.keys(params).length > 0
  return (
    <CardFeed
      query={query}
      emptyText={
        filtered
          ? 'No open jobs match these filters. Try removing one.'
          : 'No open jobs yet. Check back soon.'
      }
      countText={openRoles}
    />
  )
}

function SavedJobs() {
  const query = useSavedJobs()
  return (
    <CardFeed
      query={query}
      emptyText="No saved jobs yet. Tap the bookmark on a job to keep it here."
      countText={savedCount}
    />
  )
}

/**
 * `/jobs` - the jobs board (Figma Candidate · Jobs, 10:449; #132). Search,
 * filters and the Saved view live in the address bar. Figma's "For you" tab,
 * "Sort by Best match" and referral filters wait for matching and referrals.
 */
function JobsBoardPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => filtersFromParams(searchParams), [searchParams])
  const showSaved = searchParams.get('view') === 'saved'

  const [query, setQuery] = useState(filters.q)
  // A new key remounts the panel, so its text fields show cleared filters.
  const [panelKey, setPanelKey] = useState(0)
  const timer = useRef(null)

  const apply = (changes) =>
    setSearchParams(paramsFromFilters({ ...filters, ...changes }), { replace: true })

  const reset = () => {
    clearTimeout(timer.current)
    setQuery('')
    setPanelKey((key) => key + 1)
    setSearchParams({}, { replace: true })
  }

  const onSearch = (value) => {
    setQuery(value)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => apply({ q: value }), TYPING_DELAY_MS)
  }

  const clearChip = (chip) => {
    setPanelKey((key) => key + 1)
    apply(chip.clear)
  }

  const toggleSaved = () =>
    setSearchParams(showSaved ? paramsFromFilters(filters) : { view: 'saved' }, {
      replace: true,
    })

  const chips = activeFilterChips(filters)

  return (
    <div className={showSaved ? `${styles.page} ${styles.single}` : styles.page}>
      {showSaved ? null : (
        <JobFilters key={panelKey} filters={filters} onChange={apply} onReset={reset} />
      )}

      <section className={styles.results} aria-label={showSaved ? 'Saved jobs' : 'Jobs'}>
        <div className={styles.searchRow}>
          {showSaved ? (
            <h2 className={styles.heading}>Saved jobs</h2>
          ) : (
            <Input
              className={styles.search}
              prefix={<Icon src={searchIcon} className={styles.searchIcon} />}
              placeholder="Search roles, companies or skills"
              aria-label="Search roles, companies or skills"
              maxLength={100}
              value={query}
              onChange={(event) => onSearch(event.target.value)}
              allowClear
            />
          )}
          <Button
            icon={<Icon src={bookmarkIcon} size={16} />}
            onClick={toggleSaved}
            aria-pressed={showSaved}
            className={showSaved ? styles.savedOn : undefined}
          >
            {showSaved ? 'All jobs' : 'Saved'}
          </Button>
        </div>

        {!showSaved && chips.length ? (
          <ul className={styles.chips} aria-label="Filters in use">
            {chips.map((chip) => (
              <li key={chip.key}>
                <button
                  type="button"
                  className={styles.chip}
                  onClick={() => clearChip(chip)}
                  aria-label={`Remove filter ${chip.label}`}
                >
                  {chip.label}
                  <Icon src={xIcon} size={12} />
                </button>
              </li>
            ))}
          </ul>
        ) : null}

        {showSaved ? <SavedJobs /> : <AllJobs filters={filters} />}
      </section>
    </div>
  )
}

export default JobsBoardPage
