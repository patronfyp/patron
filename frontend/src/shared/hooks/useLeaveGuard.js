import { useEffect, useRef } from 'react'

import { App } from 'antd'
import { useBlocker } from 'react-router-dom'

/**
 * Asks before leaving a page with unsaved changes: in the app (a link, Back)
 * with a dialog, and when closing or reloading the tab with the browser's own.
 *
 * @param {boolean} when - there are unsaved changes
 * @returns {{ allowNextLeave: () => void }} call just before navigating away
 *   after a save, so that one navigation is not stopped
 */
export function useLeaveGuard(when) {
  const { modal } = App.useApp()
  // A ref: a save sets it and navigates in the same moment, before a render.
  const allowed = useRef(false)

  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      when && !allowed.current && currentLocation.pathname !== nextLocation.pathname,
  )

  // `blocker` is a new object on every render while blocked: ask once.
  const asking = useRef(false)
  useEffect(() => {
    if (blocker.state !== 'blocked' || asking.current) return
    asking.current = true
    modal.confirm({
      title: 'Leave without saving?',
      content: 'Your changes on this page will be lost.',
      okText: 'Leave',
      okButtonProps: { danger: true },
      cancelText: 'Stay',
      onOk: () => {
        asking.current = false
        blocker.proceed()
      },
      onCancel: () => {
        asking.current = false
        blocker.reset()
      },
    })
  }, [blocker, modal])

  useEffect(() => {
    if (!when) return undefined
    const warn = (event) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [when])

  return {
    allowNextLeave: () => {
      allowed.current = true
    },
  }
}
