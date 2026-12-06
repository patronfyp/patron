import { Button, Segmented } from 'antd'
import { useSearchParams } from 'react-router-dom'

import RecommendationRow from '../components/RecommendationRow'
import { useRecommendationsInfinite } from '../hooks/useRecommendations'

import styles from './MyRecommendationsPage.module.css'

const TABS = ['received', 'sent']

function Empty({ children }) {
  return <p className={styles.empty}>{children}</p>
}

/** One tab: everything I'm the recommender for, or everything about me. */
function RecommendationList({ side }) {
  const { data, isPending, isError, fetchNextPage, hasNextPage, isFetchingNextPage } =
    useRecommendationsInfinite(side)

  if (isPending) return <Empty>Loading…</Empty>
  if (isError) return <Empty>Couldn’t load these. Please refresh.</Empty>

  const items = data.pages.flatMap((page) => page.items)
  if (items.length === 0) {
    return (
      <Empty>
        {side === 'endorser'
          ? "Nothing here yet - requests to write one, and anyone you've recommended, show up here."
          : "Nothing here yet - requests you've sent, and recommendations waiting on your consent, show up here."}
      </Empty>
    )
  }

  return (
    <>
      <div className={styles.list}>
        {items.map((recommendation) => (
          <RecommendationRow key={recommendation.id} recommendation={recommendation} />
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

/**
 * "My recommendations" (5C.2): "Recommending" (I'm the endorser - asked to
 * write, or offered on my own) and "About me" (I'm the candidate - asked
 * for, or someone else's offer waiting on my consent). Figma 13:2's
 * "withdraw" and status chip live on the detail page instead of this list,
 * which otherwise matches.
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
          { value: 'received', label: 'Recommending' },
          { value: 'sent', label: 'About me' },
        ]}
      />
      <RecommendationList side={tab === 'received' ? 'endorser' : 'candidate'} />
    </div>
  )
}

export default MyRecommendationsPage
