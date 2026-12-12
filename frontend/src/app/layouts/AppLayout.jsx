import { useEffect, useState } from 'react'

import { Drawer } from 'antd'
import { Outlet, ScrollRestoration, useLocation, useMatches } from 'react-router-dom'

import { PeopleSearch } from '@/features/connections'

import styles from './AppLayout.module.css'
import Sidebar from './Sidebar'
import TopNavigation from './TopNavigation'

const DEFAULT_PAGE = { breadcrumb: ['Home', 'Overview'] }

/** The browser tab's name: the page's heading, else its last crumb. */
function tabTitle(page) {
  const last = page.breadcrumb[page.breadcrumb.length - 1]
  const name = typeof page.title === 'string' ? page.title : (last?.label ?? last)
  return name ? `${name} · Patron` : 'Patron'
}

/**
 * The frame around every signed-in page: sidebar on the left, then the top
 * navigation and the page (Figma Candidate · Overview, 10:2). A layout route -
 * pages render into the <Outlet>.
 *
 * Each route says what the top bar shows in its `handle`:
 * `{ breadcrumb: [{ label: 'Home', to: '/' }, 'Profile'], title: null }`. `title`
 * undefined means the greeting; `null` means no heading (the page has its own).
 *
 * The people-search overlay lives here, so the sidebar's and the top bar's
 * search boxes (and ⌘K / Ctrl+K) all open the same one. Below 960px the
 * sidebar opens as a drawer from the top bar's menu button.
 */
function AppLayout() {
  const matches = useMatches()
  const { pathname } = useLocation()
  const page = [...matches].reverse().find((match) => match.handle)?.handle ?? DEFAULT_PAGE
  const [searchOpen, setSearchOpen] = useState(false)
  // The drawer is open on the page it was opened on: following a link closes it.
  const [menuOpenOn, setMenuOpenOn] = useState(null)
  const menuOpen = menuOpenOn === pathname
  const closeMenu = () => setMenuOpenOn(null)
  const openSearch = () => {
    closeMenu()
    setSearchOpen(true)
  }

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchOpen(true)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  const title = tabTitle(page)
  useEffect(() => {
    document.title = title
  }, [title])

  return (
    <div className={styles.shell}>
      <Sidebar onSearch={openSearch} />
      <div className={styles.content}>
        <TopNavigation
          breadcrumb={page.breadcrumb}
          title={page.title}
          onSearch={openSearch}
          onMenu={() => setMenuOpenOn(pathname)}
        />
        <main className={styles.main}>
          <Outlet />
        </main>
      </div>
      <Drawer
        open={menuOpen}
        onClose={closeMenu}
        placement="left"
        size={252}
        closable={false}
        title={null}
        styles={{ body: { padding: 0 } }}
        destroyOnHidden
      >
        <Sidebar onSearch={openSearch} />
      </Drawer>
      <PeopleSearch open={searchOpen} onClose={() => setSearchOpen(false)} />
      {/* A new page starts at the top; Back returns to where you were. */}
      <ScrollRestoration />
    </div>
  )
}

export default AppLayout
