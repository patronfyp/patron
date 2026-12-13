/**
 * Profile strength for the All set screen, from what the user really did.
 *
 * @param {import('../api/onboarding.api').Profile} profile
 * @param {import('@/features/verification/api/verification.api').VerificationStatus | undefined} status
 * @returns {{ percent: number, nextStep: string | null, nextPath: string | null, isOneAway: boolean, remaining: number }}
 *   `nextStep` names the first thing still missing (null when everything is
 *   done), and `nextPath` is the page where it is done; `isOneAway` is true when it is the only thing missing; `remaining`
 *   is how many things are still missing
 */
// Where each missing piece is filled in.
const EDIT = '/profile/edit'
const VERIFY = '/profile/edit#emails'

export function profileStrength(profile, status) {
  const items = [
    { done: Boolean(status?.email_verified), todo: 'Verify your email', to: VERIFY },
    { done: Boolean(profile.photo_url), todo: 'Add a profile photo', to: EDIT },
    { done: Boolean(profile.headline), todo: 'Add a headline', to: EDIT },
    { done: Boolean(profile.bio), todo: 'Write a short bio', to: EDIT },
    { done: Boolean(profile.linkedin_url), todo: 'Add your LinkedIn profile', to: EDIT },
    { done: Boolean(status?.university_email), todo: 'Verify your university', to: VERIFY },
    { done: Boolean(profile.cv), todo: 'Upload your CV', to: EDIT },
    { done: profile.skills.length > 0, todo: 'Add your skills', to: EDIT },
    { done: profile.desired_roles.length > 0, todo: 'Pick the roles you want', to: EDIT },
  ]

  const done = items.filter((item) => item.done).length
  const next = items.find((item) => !item.done)
  return {
    percent: Math.round((done / items.length) * 100),
    nextStep: next?.todo ?? null,
    nextPath: next?.to ?? null,
    missing: items.filter((item) => !item.done).map(({ todo, to }) => ({ todo, to })),
    isOneAway: items.length - done === 1,
    remaining: items.length - done,
  }
}
