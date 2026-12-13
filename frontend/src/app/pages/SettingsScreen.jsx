import { SettingsPage, useAuthStore } from '@/features/auth'
import { isReferrerOnly, JobPreferences } from '@/features/onboarding'

/**
 * Account settings, with the settings other features own. Put together here so
 * the features do not import each other in a ring.
 */
function SettingsScreen() {
  const roles = useAuthStore((state) => state.user?.roles)
  // Job preferences are for someone looking for a job.
  const seeking = roles?.includes('candidate') && !isReferrerOnly(roles)

  return <SettingsPage>{seeking ? <JobPreferences /> : null}</SettingsPage>
}

export default SettingsScreen
