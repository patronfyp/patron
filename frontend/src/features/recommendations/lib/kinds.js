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
  tabReceived: 'Recommending',
  tabSent: 'About me',
  emptyReceived:
    "Nothing here yet - requests to write one, and anyone you've recommended, show up here.",
  emptySent:
    "Nothing here yet - requests you've sent, and recommendations waiting on your consent, show up here.",
}

export const REFERRAL = {
  path: 'referrals',
  noun: 'referral',
  past: 'referred',
  askTitle: 'Ask for a referral',
  offerTitle: 'Refer someone',
  sentLink: () => '/referrals?tab=sent',
  offeredLink: (id) => `/referrals/${id}`,
  viewSent: 'View your request',
  viewOffered: 'View the referral',
  home: { to: '/referrals', label: 'Back to your referrals' },
  tabReceived: 'Referring',
  tabSent: 'About me',
  emptyReceived:
    "Nothing here yet - requests to refer someone, and anyone you've referred, show up here.",
  emptySent:
    "Nothing here yet - requests you've sent, and referrals waiting on your consent, show up here.",
}
