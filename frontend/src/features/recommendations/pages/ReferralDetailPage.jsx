import { REFERRAL } from '../lib/kinds'

import RecommendationDetailPage from './RecommendationDetailPage'

/** `/referrals/:recommendationId` - the same screens, for an employee referral. */
function ReferralDetailPage() {
  return <RecommendationDetailPage kind={REFERRAL} />
}

export default ReferralDetailPage
