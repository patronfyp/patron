import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useAuthStore } from '@/features/auth'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import { getPublicProfile } from '../api/profile.api'

import ProfilePage from './ProfilePage'

vi.mock('../api/profile.api', () => ({ getPublicProfile: vi.fn() }))

const PROFILE = {
  user_id: 'u-2',
  full_name: 'Sarah Chen',
  roles: ['candidate'],
  photo_url: null,
  avatar_url: null,
  headline: 'Full-Stack Engineer',
  city: 'Lahore',
  bio: 'I build products.',
  linkedin_url: 'https://www.linkedin.com/in/sarah',
  university: 'Lahore University of Management Sciences (LUMS)',
  degree: 'BSc Computer Science',
  graduation_year: 2026,
  employer_name: 'Garner',
  job_title: null,
  skills: ['React', 'FastAPI'],
  primary_role: 'candidate',
  university_verified: true,
  employer_verified: false,
}

function renderPage(path = '/profile/u-2') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/profile/:userId" element={<ProfilePage />} />
          </Routes>
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

const verification = () =>
  screen.getByRole('heading', { name: 'Verification center' }).closest('section')

describe('ProfilePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useAuthStore.setState({ user: null })
    getPublicProfile.mockResolvedValue(PROFILE)
  })

  it('loads the profile of the user id in the URL', async () => {
    renderPage('/profile/u-2')

    await screen.findByRole('heading', { name: 'Sarah Chen', level: 1 })
    expect(getPublicProfile).toHaveBeenCalledWith('u-2')
  })

  it('shows the identity: headline with city, and the verified university chip', async () => {
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByText('Full-Stack Engineer')).toBeInTheDocument()
    expect(screen.getByText('Lahore')).toBeInTheDocument()
    expect(screen.getByText('LUMS ’26 · Verified')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Verified' })).toBeInTheDocument()
  })

  it('shows the bio, the degree and the employer', async () => {
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByText('I build products.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'BSc Computer Science' })).toBeInTheDocument()
    expect(screen.getByText('LUMS · 2026')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Garner' })).toBeInTheDocument()
  })

  it('shows the job title over the employer when there is one', async () => {
    getPublicProfile.mockResolvedValue({ ...PROFILE, job_title: 'Senior Software Engineer' })
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByRole('heading', { name: 'Senior Software Engineer' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Garner' })).not.toBeInTheDocument()
    expect(screen.getByText('Garner')).toBeInTheDocument()
  })

  it('marks an unverified employer as not verified, not as verified', async () => {
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByText('Garner · not verified')).toBeInTheDocument()
    const rows = within(verification())
    expect(rows.getByText('Employer · Garner')).toBeInTheDocument()
    expect(rows.getAllByText('Not verified')).toHaveLength(1)
    expect(rows.getAllByText('Verified')).toHaveLength(1)
  })

  it('offers "Edit profile" on your own profile', async () => {
    useAuthStore.setState({ user: { id: 'u-2' } })
    renderPage('/profile/u-2')

    expect(await screen.findByRole('button', { name: 'Edit profile' })).toBeInTheDocument()
  })

  it('does not offer "Edit profile" on someone else\'s profile', async () => {
    useAuthStore.setState({ user: { id: 'someone-else' } })
    renderPage('/profile/u-2')

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.queryByRole('button', { name: 'Edit profile' })).not.toBeInTheDocument()
  })

  it('keeps the degree in Education, not under Experience', async () => {
    renderPage()
    await screen.findByRole('heading', { name: 'Sarah Chen' })
    const card = (name) => screen.getByRole('heading', { name }).closest('section')

    expect(card('Education')).toHaveTextContent(PROFILE.degree)
    expect(card('Experience')).not.toHaveTextContent(PROFILE.degree)
  })

  it('opens the jobs that ask for a skill', async () => {
    renderPage()

    expect(await screen.findByRole('link', { name: 'React' })).toHaveAttribute(
      'href',
      '/jobs?skills=React',
    )
  })

  it('links the GitHub and portfolio the person added', async () => {
    getPublicProfile.mockResolvedValue({
      ...PROFILE,
      github_url: 'https://github.com/sarah',
      portfolio_url: 'https://sarah.dev',
    })
    renderPage()

    expect(await screen.findByRole('link', { name: 'Open GitHub' })).toHaveAttribute(
      'href',
      'https://github.com/sarah',
    )
    expect(screen.getByRole('link', { name: 'Open Portfolio' })).toHaveAttribute(
      'href',
      'https://sarah.dev',
    )
    expect(screen.getByRole('link', { name: 'GitHub of Sarah Chen' })).toHaveAttribute(
      'href',
      'https://github.com/sarah',
    )
  })

  it('shows the CV sections the server sends, with a tab for each', async () => {
    fakeNetwork((config) =>
      ok(
        config,
        config.url.endsWith('/portfolio')
          ? {
              experience: [
                {
                  title: 'Intern',
                  organisation: 'Acme',
                  location: 'Lahore',
                  start: '2025-06',
                  end: '2025-08',
                  current: false,
                  bullets: ['Wrote the billing tests.'],
                },
              ],
              education: [],
              projects: [
                {
                  title: 'Job board',
                  organisation: 'Python, FastAPI',
                  location: '',
                  start: '',
                  end: '',
                  current: false,
                  bullets: [],
                },
              ],
              certifications: [],
              languages: [{ name: 'Urdu', level: 'Native' }],
              achievements: [],
            }
          : {},
      ),
    )
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Job board' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Intern' })).toBeInTheDocument()
    expect(screen.getByText('Jun 2025 – Aug 2025')).toBeInTheDocument()
    expect(screen.getByText('Urdu · Native')).toBeInTheDocument()
    const tabs = within(screen.getByRole('navigation', { name: 'Profile sections' }))
    expect(tabs.getByRole('button', { name: 'Projects' })).toBeInTheDocument()
    expect(tabs.queryByRole('button', { name: 'Certifications' })).not.toBeInTheDocument()
    restoreNetwork()
  })

  it('scores trust only from what can be checked', async () => {
    renderPage()

    const card = (await screen.findByRole('heading', { name: 'Trust & Credibility' })).closest(
      'section',
    )
    // A verified university and a LinkedIn link: two of the five checks.
    expect(card).toHaveTextContent('40%')
  })

  it('on your own profile, every section says where it is edited', async () => {
    useAuthStore.setState({ user: { id: 'u-2' } })
    renderPage('/profile/u-2')
    await screen.findByRole('heading', { name: 'Sarah Chen' })

    for (const name of ['Education', 'Projects', 'Skills', 'Certifications', 'Languages']) {
      expect(screen.getByRole('button', { name: `${name} options` })).toBeInTheDocument()
    }
    await userEvent.click(screen.getByRole('button', { name: 'Education options' }))
    expect(await screen.findByRole('link', { name: 'Edit degree and year' })).toHaveAttribute(
      'href',
      '/profile/edit#edit-education',
    )
  })

  it('offers no editing on someone else’s profile', async () => {
    useAuthStore.setState({ user: { id: 'someone-else' } })
    renderPage('/profile/u-2')
    await screen.findByRole('heading', { name: 'Sarah Chen' })

    expect(screen.queryByRole('button', { name: /options$/ })).not.toBeInTheDocument()
  })

  it('lists the skills', async () => {
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByText('React')).toBeInTheDocument()
    expect(screen.getByText('FastAPI')).toBeInTheDocument()
  })

  it('links LinkedIn only when the address is a web link', async () => {
    renderPage()
    expect(await screen.findByRole('link', { name: 'Open LinkedIn' })).toHaveAttribute(
      'href',
      'https://www.linkedin.com/in/sarah',
    )
  })

  it('does not render a link for an address that is not http(s)', async () => {
    getPublicProfile.mockResolvedValue({ ...PROFILE, linkedin_url: 'javascript:alert(1)' })
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.queryByRole('link', { name: /LinkedIn/ })).not.toBeInTheDocument()
  })

  it('says so when there is nothing to show instead of leaving a card blank', async () => {
    getPublicProfile.mockResolvedValue({
      ...PROFILE,
      bio: null,
      headline: null,
      city: null,
      linkedin_url: null,
      university: null,
      degree: null,
      graduation_year: null,
      employer_name: null,
      skills: [],
      university_verified: false,
    })
    renderPage()

    await screen.findByRole('heading', { name: 'Sarah Chen' })
    expect(screen.getByText('No bio added yet.')).toBeInTheDocument()
    expect(screen.getByText('No work experience added yet.')).toBeInTheDocument()
    expect(screen.getByText('No education added yet.')).toBeInTheDocument()
    expect(screen.getByText('Nothing to verify yet.')).toBeInTheDocument()
    expect(screen.getByText('No skills added yet.')).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: 'Verified' })).not.toBeInTheDocument()
  })

  it('shows a loading state while the profile loads', () => {
    getPublicProfile.mockReturnValue(new Promise(() => {}))
    renderPage()

    expect(screen.getByRole('status', { name: 'Loading profile' })).toBeInTheDocument()
  })

  it.each([404, 422])('says the profile is not found on a %i', async (status) => {
    getPublicProfile.mockRejectedValue(Object.assign(new Error('failed'), { response: { status } }))
    renderPage()

    expect(await screen.findByText('Profile not found')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute('href', '/')
    expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument()
  })

  it('offers a retry on a failure that might pass, and shows the profile once it does', async () => {
    getPublicProfile.mockRejectedValueOnce(
      Object.assign(new Error('failed'), { response: { status: 503 } }),
    )
    getPublicProfile.mockRejectedValueOnce(
      Object.assign(new Error('failed'), { response: { status: 503 } }),
    )
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Retry' }))

    expect(await screen.findByRole('heading', { name: 'Sarah Chen' })).toBeInTheDocument()
  })

  describe('Recommend for a job', () => {
    afterEach(() => restoreNetwork())

    function setupRelationship(relationship) {
      fakeNetwork((config) => {
        if (config.url === '/api/v1/connections/with/u-2' && config.method === 'get') {
          return ok(config, relationship)
        }
        if (config.method === 'get' && config.url === '/api/v1/jobs') {
          return ok(config, {
            items: [
              {
                id: 'j-1',
                title: 'Backend Engineer',
                status: 'open',
                location: 'Lahore',
                work_mode: 'hybrid',
                company: { name: 'Garner' },
              },
            ],
            total: 1,
          })
        }
        if (config.method === 'post' && config.url === '/api/v1/recommendations') {
          return ok(config, { id: 'r-1' })
        }
        return ok(config, {})
      })
    }

    it('offers it for a connection', async () => {
      useAuthStore.setState({ user: { id: 'someone-else' } })
      setupRelationship({ user_id: 'u-2', status: 'connected', request_id: null, mutual_count: 0 })
      renderPage()

      expect(await screen.findByRole('button', { name: 'Recommend for a job' })).toBeInTheDocument()
    })

    it('hides it for someone not yet connected', async () => {
      useAuthStore.setState({ user: { id: 'someone-else' } })
      setupRelationship({ user_id: 'u-2', status: 'none', request_id: null, mutual_count: 0 })
      renderPage()

      await screen.findByRole('heading', { name: 'Sarah Chen' })
      expect(screen.queryByRole('button', { name: 'Recommend for a job' })).not.toBeInTheDocument()
    })

    it('picks an open job, writes it up, and sends it for consent', async () => {
      const user = userEvent.setup()
      useAuthStore.setState({ user: { id: 'someone-else' } })
      setupRelationship({ user_id: 'u-2', status: 'connected', request_id: null, mutual_count: 0 })
      renderPage()

      await user.click(await screen.findByRole('button', { name: 'Recommend for a job' }))
      await user.click(await screen.findByText('Backend Engineer'))
      await user.type(
        screen.getByLabelText('Write your recommendation'),
        'Sarah is a reliable engineer who ships on time and owns problems end to end.',
      )
      await user.click(screen.getByRole('button', { name: 'Send for consent' }))

      expect(await screen.findByText('Sent for their consent')).toBeInTheDocument()
    })
  })
})
