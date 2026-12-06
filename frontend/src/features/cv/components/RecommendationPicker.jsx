import { Button } from 'antd'
import { Link } from 'react-router-dom'

import PersonAvatar from '@/shared/components/PersonAvatar/PersonAvatar'

import { useReceivedRecommendations } from '../hooks/useReceivedRecommendations'

import styles from './RecommendationPicker.module.css'

/** How many a CV can show (backend `MAX_RECOMMENDATIONS`, ADR 0030). */
export const MAX_SHOWN = 5

function Quote({ item, action }) {
  return (
    <li className={styles.item}>
      <PersonAvatar person={item.endorser} />
      <div className={styles.text}>
        <p className={styles.name}>{item.endorser.full_name}</p>
        <p className={styles.job}>{`For ${item.job.title}, ${item.job.company.name}`}</p>
        <p className={styles.quote}>{item.recommendation}</p>
      </div>
      {action}
    </li>
  )
}

/**
 * Choose which of the recommendations I received show on this CV: up to 5,
 * submitted ones only. Used inside a Form.Item, which passes `value` (the
 * chosen ids) and `onChange`. The CV keeps the ids; the server loads the text
 * on every read, so a recommendation that is withdrawn later just disappears.
 *
 * @param {{ value?: string[], onChange?: (ids: string[]) => void }} props
 */
function RecommendationPicker({ value = [], onChange }) {
  const { data, isPending, isError, refetch } = useReceivedRecommendations()

  if (isPending) return <p className={styles.message}>Loading your recommendations…</p>
  if (isError) {
    return (
      <p className={styles.message}>
        Couldn’t load your recommendations.{' '}
        <Button type="link" className={styles.retry} onClick={() => refetch()}>
          Try again
        </Button>
      </p>
    )
  }
  if (data.length === 0) {
    return (
      <p className={styles.message}>
        No recommendations yet. <Link to="/recommendations">Ask a connection</Link> and they can go
        on your CV once they write one.
      </p>
    )
  }

  // Ids of ones withdrawn since are dropped the next time the choice changes.
  const known = new Set(data.map((item) => item.id))
  const chosenIds = value.filter((id) => known.has(id))
  const byId = new Map(data.map((item) => [item.id, item]))
  const chosen = chosenIds.map((id) => byId.get(id))
  const others = data.filter((item) => !chosenIds.includes(item.id))
  const full = chosenIds.length >= MAX_SHOWN

  return (
    <div className={styles.picker}>
      <p className={styles.count}>{`On this CV: ${chosenIds.length}/${MAX_SHOWN}`}</p>
      {chosen.length > 0 ? (
        <ul className={styles.list} aria-label="On this CV">
          {chosen.map((item) => (
            <Quote
              key={item.id}
              item={item}
              action={
                <Button
                  size="small"
                  onClick={() => onChange?.(chosenIds.filter((id) => id !== item.id))}
                  aria-label={`Remove the recommendation from ${item.endorser.full_name}`}
                >
                  Remove
                </Button>
              }
            />
          ))}
        </ul>
      ) : null}
      {others.length > 0 ? (
        <>
          <p className={styles.count}>Your other recommendations</p>
          <ul className={styles.list} aria-label="Other recommendations">
            {others.map((item) => (
              <Quote
                key={item.id}
                item={item}
                action={
                  <Button
                    size="small"
                    disabled={full}
                    onClick={() => onChange?.([...chosenIds, item.id])}
                    aria-label={`Add the recommendation from ${item.endorser.full_name}`}
                  >
                    Add
                  </Button>
                }
              />
            ))}
          </ul>
        </>
      ) : null}
      {full ? (
        <p className={styles.count}>A CV shows up to {MAX_SHOWN}. Remove one to add another.</p>
      ) : null}
    </div>
  )
}

export default RecommendationPicker
