import { Segmented } from 'antd'
import { useSearchParams } from 'react-router-dom'

import RecommendationRow from '../components/RecommendationRow'
import { useRecommendationsList } from '../hooks/useRecommendations'

import styles from './MyRecommendationsPage.module.css'

const TABS = ['received', 'sent']

function Empty({ children }) {
  return <p className={styles.empty}>{children}</p>
}

/** One tab: my requests, or the ones I'm asked to write. */
function RecommendationList({ side }) {
  const { data, isPending, isError } = useRecommendationsList({ side })

  if (isPending) return <Empty>Loading…</Empty>
  if (isError) return <Empty>Couldn’t load these. Please refresh.</Empty>
  if (data.items.length === 0) {
    return (
      <Empty>
        {side === 'endorser'
          ? 'No one has asked you for a recommendation yet.'
          : "You haven't asked anyone for a recommendation yet. Find an open job and ask a connection."}
      </Empty>
    )
  }

  return (
    <div className={styles.list}>
      {data.items.map((recommendation) => (
        <RecommendationRow key={recommendation.id} recommendation={recommendation} />
      ))}
    </div>
  )
}

/**
 * "My recommendations" (5C.2): received (asked to write) and sent (asked
 * for). Figma 13:2's "withdraw" and status chip live on the detail page
 * instead of this list, which otherwise matches.
 */
function MyRecommendationsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = TABS.includes(searchParams.get('tab')) ? searchParams.get('tab') : 'received'

  return (
    <div className={styles.page}>
      <Segmented
        value={tab}
        onChange={(value) =>
          setSearchParams(value === 'received' ? {} : { tab: value }, { replace: true })
        }
        options={[
          { value: 'received', label: 'Received' },
          { value: 'sent', label: 'Sent' },
        ]}
      />
      <RecommendationList side={tab === 'received' ? 'endorser' : 'candidate'} />
    </div>
  )
}

export default MyRecommendationsPage
