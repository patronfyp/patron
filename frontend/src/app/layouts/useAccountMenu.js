import { useNavigate } from 'react-router-dom'

import { useAuthStore, useLogout } from '@/features/auth'

/**
 * The account menu, the same wherever it opens: the sidebar's account button
 * and the avatar at the top right. Props for antd's `<Dropdown menu={...}>`.
 */
export function useAccountMenu() {
  const navigate = useNavigate()
  const logout = useLogout()
  const userId = useAuthStore((state) => state.user?.id)

  return {
    items: [
      { key: 'profile', label: 'View profile' },
      { key: 'edit', label: 'Edit profile' },
      { key: 'settings', label: 'Settings' },
      { type: 'divider' },
      { key: 'logout', label: 'Sign out', danger: true },
    ],
    onClick: ({ key }) => {
      if (key === 'logout') logout()
      if (key === 'profile') navigate(`/profile/${userId}`)
      if (key === 'edit') navigate('/profile/edit')
      if (key === 'settings') navigate('/settings')
    },
  }
}
