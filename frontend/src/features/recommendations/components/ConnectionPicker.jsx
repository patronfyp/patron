import { useEffect, useState } from 'react'

import { Input } from 'antd'

import searchIcon from '@/assets/icons/search-16.svg'
import { personSubline, useConnections } from '@/features/connections'
import Icon from '@/shared/components/Icon/Icon'
import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import styles from './ConnectionPicker.module.css'

const SEARCH_DELAY_MS = 300

/**
 * Pick one of my connections - only a connection can be asked for a
 * recommendation (the backend rejects anyone else, 422).
 *
 * @param {object} props
 * @param {(person: import('@/features/connections/api/connections.api').PersonSummary) => void} props.onPick
 */
function ConnectionPicker({ onPick }) {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  const { data, isPending, isError } = useConnections({ q: query || undefined, limit: 50 })
  const items = data?.items ?? []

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
        {items.map(({ person }) => (
          <li key={person.user_id}>
            <button type="button" className={styles.row} onClick={() => onPick(person)}>
              <PersonAvatar person={person} />
              <span className={styles.text}>
                <span className={styles.name}>{person.full_name}</span>
                <span className={styles.subline}>{personSubline(person)}</span>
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
        allowClear
      />
      <div className={styles.results}>{body}</div>
    </div>
  )
}

export default ConnectionPicker
