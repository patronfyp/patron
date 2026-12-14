import { useMemo, useRef, useState } from 'react'

import { Button, Input } from 'antd'
import { Link, useSearchParams } from 'react-router-dom'

import bookmarkIcon from '@/assets/icons/bookmark-16.svg'
import searchIcon from '@/assets/icons/search-16.svg'
import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import xIcon from '@/assets/icons/x-12.svg'
import { useAuthStore } from '@/features/auth'
import Icon from '@/shared/components/Icon/Icon'

import JobFeed from '../components/JobFeed'
import JobFilters, { TYPING_DELAY_MS } from '../components/JobFilters'
import { useJobSearch, useSavedJobs } from '../hooks/useBoard'
import {
  activeFilterChips,
  apiParams,
  filtersFromParams,
  paramsFromFilters,
} from '../lib/boardFilters'

import styles from './JobsBoardPage.module.css'

const openRoles = (total) => `${total} open ${total === 1 ? 'role' : 'roles'}`
const savedCount = (total) => `${total} saved`
const forYouCount = (total) => `${total} ${total === 1 ? 'job' : 'jobs'} for you`

const NO_MATCHES = (
  <>
    No open job lists a skill you have yet.{' '}
    <Link to="/profile/edit">Add skills to your profile</Link> to get matches.
  </>
)

/** All open jobs, or with `forYou` the ones listing a skill on my profile, best match first. */
function AllJobs({ filters, forYou }) {
  const filterParams = useMemo(() => apiParams(filters), [filters])
  const params = useMemo(
    () => (forYou ? { ...filterParams, for_you: true } : filterParams),
    [filterParams, forYou],
  )
  const query = useJobSearch(params)
  const filtered = Object.keys(filterParams).length > 0
  let emptyText = 'No open jobs yet. Check back soon.'
  if (filtered) {
    emptyText = `No ${forYou ? 'jobs for you' : 'open jobs'} match these filters. Try removing one.`
  } else if (forYou) {
    emptyText = NO_MATCHES
  }
  return (
    <JobFeed query={query} emptyText={emptyText} countText={forYou ? forYouCount : openRoles} />
  )
}

function SavedJobs() {
  const query = useSavedJobs()
  return (
    <JobFeed
      query={query}
      emptyText="No saved jobs yet. Tap the bookmark on a job to keep it here."
      countText={savedCount}
    />
  )
}

/**
 * `/jobs` - the jobs board (#132). A dark search header, filters on the left
 * and the jobs as rows. Search,
 * filters, the Saved view and "For you" (jobs listing a skill on my profile,
 * best match first, Module 10.7) live in the address bar. Referral filters
 * wait for referrals.
 */
function JobsBoardPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => filtersFromParams(searchParams), [searchParams])
  const isCandidate = useAuthStore((state) => state.user?.roles?.includes('candidate') ?? false)
  const showSaved = searchParams.get('view') === 'saved'
  // Only a candidate has skills to be matched on.
  const forYou = isCandidate && searchParams.get('view') === 'for_you'
  const keepView = forYou ? { view: 'for_you' } : {}

  const [query, setQuery] = useState(filters.q)
  // A new key remounts the panel, so its text fields show cleared filters.
  const [panelKey, setPanelKey] = useState(0)
  const timer = useRef(null)

  const apply = (changes) =>
    setSearchParams(paramsFromFilters({ ...filters, ...changes }, keepView), { replace: true })

  const reset = () => {
    clearTimeout(timer.current)
    setQuery('')
    setPanelKey((key) => key + 1)
    setSearchParams(keepView, { replace: true })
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

  // Search and filters stay while switching between all jobs and "for you".
  const toggleForYou = () =>
    setSearchParams(paramsFromFilters(filters, forYou ? {} : { view: 'for_you' }), {
      replace: true,
    })

  const chips = activeFilterChips(filters)

  return (
    <div className={styles.page}>
      <header className={styles.hero}>
        <div className={styles.intro}>
          <h2 className={styles.heading}>{showSaved ? 'Saved jobs' : 'Find your next role'}</h2>
          <p className={styles.lead}>
            {showSaved
              ? 'The roles you bookmarked, kept in one place.'
              : 'Search open roles by title, company or skill.'}
          </p>
        </div>

        <div className={styles.searchRow}>
          {showSaved ? null : (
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
          {isCandidate && !showSaved ? (
            <Button
              icon={<Icon src={sparkleIcon} size={16} />}
              onClick={toggleForYou}
              aria-pressed={forYou}
              className={forYou ? `${styles.toggle} ${styles.on}` : styles.toggle}
            >
              For you
            </Button>
          ) : null}
          <Button
            icon={<Icon src={bookmarkIcon} size={16} />}
            onClick={toggleSaved}
            aria-pressed={showSaved}
            className={showSaved ? `${styles.toggle} ${styles.on}` : styles.toggle}
          >
            {showSaved ? 'All jobs' : 'Saved'}
          </Button>
        </div>
      </header>

      {showSaved ? null : (
        <JobFilters key={panelKey} filters={filters} onChange={apply} onReset={reset} />
      )}

      <section
        className={showSaved ? `${styles.results} ${styles.wide}` : styles.results}
        aria-label={showSaved ? 'Saved jobs' : 'Jobs'}
      >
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

        {showSaved ? <SavedJobs /> : <AllJobs filters={filters} forYou={forYou} />}
      </section>
    </div>
  )
}

export default JobsBoardPage
