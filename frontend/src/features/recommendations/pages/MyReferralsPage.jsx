import { REFERRAL } from '../lib/kinds'

import MyRecommendationsPage from './MyRecommendationsPage'

/** `/referrals` (#206): the same list, for employee referrals. */
function MyReferralsPage() {
  return <MyRecommendationsPage kind={REFERRAL} />
}

export default MyReferralsPage
