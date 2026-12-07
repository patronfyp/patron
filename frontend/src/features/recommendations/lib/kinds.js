/**
 * Recommendations and employee referrals are one flow with different words
 * (the backend's endorsements/kinds.py). `path` is both the API's and the
 * app's, and keeps their query caches apart.
 */
export const RECOMMENDATION = {
  path: 'recommendations',
  noun: 'recommendation',
  past: 'recommended',
  askTitle: 'Ask for a recommendation',
  offerTitle: 'Recommend someone',
  sentLink: () => '/recommendations?tab=sent',
  offeredLink: () => '/recommendations?tab=received',
  viewSent: 'View your requests',
  viewOffered: 'View your recommendations',
  home: { to: '/recommendations', label: 'Back to your recommendations' },
}

export const REFERRAL = {
  path: 'referrals',
  noun: 'referral',
  past: 'referred',
  askTitle: 'Ask for a referral',
  offerTitle: 'Refer someone',
  // No list page yet (#206), so these open the referral itself.
  sentLink: (id) => `/referrals/${id}`,
  offeredLink: (id) => `/referrals/${id}`,
  viewSent: 'View your request',
  viewOffered: 'View the referral',
  home: { to: '/jobs', label: 'Browse open jobs' },
}
