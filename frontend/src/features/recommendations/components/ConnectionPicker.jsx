import { useEffect, useState } from 'react'

import { Input, Tag } from 'antd'

import searchIcon from '@/assets/icons/search-16.svg'
import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { useAiStatus } from '@/features/ai'
import { personSubline, useConnections } from '@/features/connections'
import Icon from '@/shared/components/Icon/Icon'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useRecommenderReasons, useRecommenderSuggestions } from '../hooks/useRecommendations'

import styles from './ConnectionPicker.module.css'

const SEARCH_DELAY_MS = 300
// One shared empty list: `?? []` would make a new array on every render while
// there is no data, and the highlight reset below compares lists by identity,
// so it would re-render without end (typing while loading, or after an error).
const NO_ITEMS = []

/**
 * Pick one of my connections - only a connection can be asked for a
 * recommendation (the backend rejects anyone else, 422).
 *
 * With a `jobId` the list is ordered by who could recommend me best for that
 * job, the best few tagged "Best fit", each with the reasons (Module 10.8).
 *
 * @param {object} props
 * @param {(person: import('@/features/connections/api/connections.api').PersonSummary) => void} props.onPick
 * @param {string} [props.jobId]
 */
function ConnectionPicker({ onPick, jobId }) {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  const params = { q: query || undefined, limit: 50 }
  const connections = useConnections(params, { enabled: !jobId })
  const suggestions = useRecommenderSuggestions({ ...params, jobId }, { enabled: Boolean(jobId) })
  const { data, isPending, isError } = jobId ? suggestions : connections
  const items = data?.items ?? NO_ITEMS

  // The AI words the reasons for the best few, once there is a list and only
  // when someone is tagged: no tag, nothing to say.
  const { data: aiAvailable } = useAiStatus()
  const hasBestFit = items.some((item) => item.best_fit)
  const { data: aiReasons } = useRecommenderReasons(jobId, {
    enabled: Boolean(aiAvailable) && hasBestFit && !query,
  })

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
      onPick(items[active].person)
    }
  }

  let body = null
  if (isPending) {
    body = <p className={styles.hint}>Loading your connections…</p>
  } else if (isError) {
    body = <p className={styles.hint}>Couldn’t load your connections. Please try again.</p>
  } else if (items.length === 0) {
    body = (
      <p className={styles.hint}>
        {query
          ? `No connection matches “${query}”.`
          : 'You have no connections yet. Connect with someone first.'}
      </p>
    )
  } else {
    body = (
      <ul className={styles.list} role="listbox" aria-label="Your connections">
        {items.map(({ person, best_fit: bestFit, reasons }, index) => (
          <li key={person.user_id} role="option" aria-selected={index === active}>
            <button
              type="button"
              className={index === active ? `${styles.row} ${styles.active}` : styles.row}
              onMouseEnter={() => setActive(index)}
              onClick={() => onPick(person)}
            >
              <PersonAvatar person={person} />
              <span className={styles.text}>
                <span className={styles.name}>
                  {person.full_name}
                  {bestFit ? (
                    <Tag color="success" className={styles.tag}>
                      Best fit
                    </Tag>
                  ) : null}
                </span>
                <span className={styles.subline}>{personSubline(person)}</span>
                {aiReasons?.[person.user_id] ? (
                  <span className={styles.reasons}>
                    <Icon src={sparkleIcon} size={12} className={styles.sparkle} />
                    {aiReasons[person.user_id]}
                  </span>
                ) : reasons?.length ? (
                  <span className={styles.reasons}>{reasons.join(' · ')}</span>
                ) : null}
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
        placeholder="Search your connections"
        aria-label="Search your connections"
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={onKeyDown}
        allowClear
      />
      <div className={styles.results}>{body}</div>
    </div>
  )
}

export default ConnectionPicker
