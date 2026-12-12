import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useAuthStore } from '@/features/auth'
import { appResponder } from '@/test/appData'
import { fakeNetwork, restoreNetwork } from '@/test/fakeNetwork'

import NotFoundPage from '../pages/NotFoundPage'
import RouteErrorPage from '../pages/RouteErrorPage'

import AppLayout from './AppLayout'

const user = {
  id: 'u-1',
  email: 'abdul@example.com',
  full_name: 'Abdul Rafay',
  roles: ['candidate'],
}

function Broken() {
  throw new Error('render failed')
}

/** The shell with the routes these tests walk through, as the app declares them. */
function renderAt(path) {
  const router = createMemoryRouter(
    [
      {
        element: <AppLayout />,
        errorElement: <RouteErrorPage />,
        children: [
          {
            index: true,
            element: <p>Overview page</p>,
            handle: { breadcrumb: ['Home', 'Overview'] },
          },
          {
            path: 'jobs',
            element: <p>Jobs page</p>,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'Jobs'], title: 'Jobs' },
          },
          {
            path: 'jobs/:jobId',
            element: <p>One job</p>,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Jobs', to: '/jobs' }, 'Job'],
              title: null,
            },
          },
          {
            path: 'profile/edit',
            element: <p>Edit profile page</p>,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Profile', to: '/profile/:me' },
                'Edit',
              ],
              title: null,
            },
          },
          { path: 'profile/:userId', element: <p>Profile page</p> },
          { path: 'broken', element: <Broken /> },
          {
            path: '*',
            element: <NotFoundPage />,
            handle: { breadcrumb: ['Home', 'Not found'], title: null },
          },
        ],
      },
    ],
    { initialEntries: [path] },
  )
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <RouterProvider router={router} />
      </AntApp>
    </QueryClientProvider>,
  )
  return router
}

const breadcrumb = () => screen.getByRole('navigation', { name: 'Breadcrumb' })

describe('the breadcrumb', () => {
  beforeEach(() => {
    fakeNetwork(appResponder())
    useAuthStore.setState({ user })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null })
  })

  it('links every step back, but not the page you are on', async () => {
    const userEvents = userEvent.setup()
    const router = renderAt('/jobs/j-1')

    const trail = within(breadcrumb())
    expect(trail.getByRole('link', { name: 'Home' })).toHaveAttribute('href', '/')
    expect(trail.queryByRole('link', { name: 'Job' })).not.toBeInTheDocument()
    expect(trail.getByText('Job').closest('li')).toHaveAttribute('aria-current', 'page')

    await userEvents.click(trail.getByRole('link', { name: 'Jobs' }))
    expect(router.state.location.pathname).toBe('/jobs')
  })

  it('points "Profile" at your own profile', () => {
    renderAt('/profile/edit')

    expect(within(breadcrumb()).getByRole('link', { name: 'Profile' })).toHaveAttribute(
      'href',
      '/profile/u-1',
    )
  })

  it('names the browser tab after the page', () => {
    renderAt('/jobs')
    expect(document.title).toBe('Jobs · Patron')
  })
})

describe('on a narrow screen', () => {
  beforeEach(() => {
    fakeNetwork(appResponder())
    useAuthStore.setState({ user })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null })
  })

  it('opens the navigation from the menu button and closes it after a link', async () => {
    const userEvents = userEvent.setup()
    const router = renderAt('/')

    // Shown by CSS below 960px only; the test DOM has no screen width, so it counts as hidden.
    await userEvents.click(screen.getByLabelText('Open navigation'))
    const drawer = await screen.findByRole('dialog')
    await userEvents.click(within(drawer).getByRole('link', { name: 'Jobs' }))

    expect(router.state.location.pathname).toBe('/jobs')
    // Closed: antd keeps the panel for its closing animation, then drops it.
    await waitFor(() => expect(document.querySelector('.ant-drawer-open')).toBeNull())
  })
})

describe('pages that are not there, or that fail', () => {
  beforeEach(() => {
    fakeNetwork(appResponder())
    useAuthStore.setState({ user })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null })
    vi.restoreAllMocks()
  })

  it('says a made-up address does not exist, inside the app', async () => {
    const userEvents = userEvent.setup()
    const router = renderAt('/nothing-here')

    expect(screen.getByRole('heading', { name: 'This page doesn’t exist' })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Workspace' })).toBeInTheDocument()

    await userEvents.click(screen.getByRole('button', { name: 'Go to Overview' }))
    expect(router.state.location.pathname).toBe('/')
  })

  it('shows a plain error page, with a way out, when a page fails to render', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    renderAt('/broken')

    expect(
      screen.getByRole('heading', { name: 'Something went wrong on this page' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reload' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to Overview' })).toHaveAttribute('href', '/')
  })
})
