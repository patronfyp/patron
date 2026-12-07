import awardIcon from '@/assets/icons/award-20.svg'
import checkCircleIcon from '@/assets/icons/check-circle-15.svg'
import shieldIcon from '@/assets/icons/shield-15.svg'
import usersIcon from '@/assets/icons/users-16.svg'

/**
 * The panel's tabs (Figma 14:914). `categories` is which notification
 * categories a tab shows; `null` means all of them.
 */
export const TABS = [
  { key: 'all', label: 'All', categories: null },
  { key: 'referrals', label: 'Referrals', categories: ['referrals'] },
  { key: 'verification', label: 'Verification', categories: ['verification'] },
]

/**
 * Icon, colour and tab for each notification `type`. An unknown type uses
 * `FALLBACK_META`, so a new one never breaks the panel.
 */
const TYPE_META = {
  email_verified: { icon: checkCircleIcon, tone: 'success', category: 'verification' },
  document_uploaded: { icon: shieldIcon, tone: 'warning', category: 'verification' },
  // Connections (#119): no tab of their own yet, so they show under All.
  connection_request: { icon: usersIcon, tone: 'neutral', category: 'connections' },
  connection_accepted: { icon: usersIcon, tone: 'success', category: 'connections' },
  // Recommendations (#145): no tab of their own yet either.
  recommendation_requested: { icon: awardIcon, tone: 'neutral', category: 'recommendations' },
  recommendation_submitted: { icon: awardIcon, tone: 'success', category: 'recommendations' },
  recommendation_declined: { icon: awardIcon, tone: 'neutral', category: 'recommendations' },
  recommendation_withdrawn: { icon: awardIcon, tone: 'neutral', category: 'recommendations' },
  recommendation_offered: { icon: awardIcon, tone: 'neutral', category: 'recommendations' },
  recommendation_accepted: { icon: awardIcon, tone: 'success', category: 'recommendations' },
  recommendation_answered: { icon: awardIcon, tone: 'neutral', category: 'recommendations' },
  // Employee referrals (#202).
  referral_answered: { icon: awardIcon, tone: 'neutral', category: 'referrals' },
  referral_requested: { icon: awardIcon, tone: 'neutral', category: 'referrals' },
  referral_submitted: { icon: awardIcon, tone: 'success', category: 'referrals' },
  referral_declined: { icon: awardIcon, tone: 'neutral', category: 'referrals' },
  referral_withdrawn: { icon: awardIcon, tone: 'neutral', category: 'referrals' },
  referral_offered: { icon: awardIcon, tone: 'neutral', category: 'referrals' },
  referral_accepted: { icon: awardIcon, tone: 'success', category: 'referrals' },
}

const FALLBACK_META = { icon: null, tone: 'neutral', category: 'other' }

/** @param {string} type - a Notification's `type` */
export function getTypeMeta(type) {
  return TYPE_META[type] ?? FALLBACK_META
}

/**
 * The notifications a tab shows.
 *
 * @param {import('../api/notifications.api').Notification[]} items
 * @param {string} tabKey
 */
export function filterByTab(items, tabKey) {
  const { categories } = TABS.find((tab) => tab.key === tabKey) ?? TABS[0]
  if (!categories) return items
  return items.filter((item) => categories.includes(getTypeMeta(item.type).category))
}

/**
 * Only an app path is followed from a notification: a path starting with a
 * single "/". A full URL or "//host" would send the user off-site.
 *
 * @param {string | null} link
 */
export function isAppPath(link) {
  return typeof link === 'string' && link.startsWith('/') && !link.startsWith('//')
}
