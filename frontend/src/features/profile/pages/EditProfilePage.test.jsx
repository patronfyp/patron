import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { AxiosError } from 'axios'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { useAuthStore } from '@/features/auth'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import EditProfilePage from './EditProfilePage'

const MY_PROFILE = {
  headline: 'Backend engineer',
  city: null,
  phone: null,
  linkedin_url: null,
  bio: 'I build APIs.',
  photo_url: null,
  university: null,
  degree: null,
  graduation_year: null,
  employer_name: null,
  cv: null,
  skills: ['Python'],
  primary_role: 'backend',
  desired_roles: [],
  work_mode: null,
  preferred_locations: [],
  salary_min: null,
  salary_max: null,
  available_from: null,
  open_to_referrers: false,
  job_title: 'Senior Software Engineer',
  team: 'Payments',
  referral_teams: ['backend'],
  monthly_referral_limit: 5,
  accept_alumni_requests: true,
  accept_any_verified_requests: false,
  onboarding_step: 7,
}

const NOT_VERIFIED = {
  email: 'rohan@example.com',
  email_verified: true,
  university_email: null,
  employer_email: null,
  documents: [],
}

/** GET /verification/me gets `status`; every other GET gets `profile`. */
function serve(profile, status = NOT_VERIFIED, patches = []) {
  fakeNetwork((config) => {
    if (config.method === 'patch') {
      patches.push(JSON.parse(config.data))
      return ok(config, profile)
    }
    return ok(config, config.url.includes('/verification/') ? status : profile)
  })
  return patches
}

function signInAs(roles) {
  useAuthStore.setState({
    user: { id: 'u-1', full_name: 'Rohan Zubair', roles },
    accessToken: 'token',
  })
}

function unprocessable(config, detail) {
  const response = {
    data: { detail },
    status: 422,
    statusText: 'Unprocessable',
    headers: {},
    config,
  }
  return new AxiosError(
    'Request failed with status code 422',
    'ERR_BAD_REQUEST',
    config,
    null,
    response,
  )
}

function renderPage() {
  // A data router, as in the app: the page asks before leaving unsaved changes.
  const router = createMemoryRouter(
    [
      { path: '/profile/edit', element: <EditProfilePage /> },
      { path: '/profile/:userId', element: <div>Profile screen</div> },
    ],
    { initialEntries: ['/profile/edit'] },
  )
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <RouterProvider router={router} />
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('EditProfilePage', () => {
  beforeEach(() => {
    useAuthStore.setState({
      user: { id: 'u-1', full_name: 'Rohan Zubair', roles: ['candidate'] },
      accessToken: 'token',
    })
  })

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null, accessToken: null })
  })

  it('starts from the saved profile', async () => {
    fakeNetwork((config) => ok(config, MY_PROFILE))
    renderPage()

    expect(await screen.findByLabelText('Headline')).toHaveValue('Backend engineer')
    expect(screen.getByLabelText('Short bio')).toHaveValue('I build APIs.')
  })

  it('saves with PATCH /profile/me and returns to the profile', async () => {
    const patches = []
    fakeNetwork((config) => {
      if (config.method === 'patch') {
        patches.push(JSON.parse(config.data))
        return ok(config, { ...MY_PROFILE, headline: 'Platform engineer' })
      }
      return ok(config, MY_PROFILE)
    })
    renderPage()

    const headline = await screen.findByLabelText('Headline')
    await userEvent.clear(headline)
    await userEvent.type(headline, 'Platform engineer')
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('Profile screen')).toBeInTheDocument()
    expect(patches).toHaveLength(1)
    expect(patches[0]).toMatchObject({ headline: 'Platform engineer', bio: 'I build APIs.' })
  })

  it("shows the backend's validation error under its field and stays on the page", async () => {
    fakeNetwork((config) => {
      if (config.method === 'patch') {
        throw unprocessable(config, [{ loc: ['body', 'bio'], msg: 'Bio is too long' }])
      }
      return ok(config, MY_PROFILE)
    })
    renderPage()

    await screen.findByLabelText('Short bio')
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

    expect((await screen.findAllByText('Bio is too long')).length).toBeGreaterThan(0)
    expect(screen.queryByText('Profile screen')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  })

  describe('Referrer settings', () => {
    it('are hidden from a user who does not refer', async () => {
      serve(MY_PROFILE)
      renderPage()

      await screen.findByLabelText('Headline')
      expect(screen.queryByRole('heading', { name: 'Referrer settings' })).not.toBeInTheDocument()
      expect(screen.queryByLabelText('Job title')).not.toBeInTheDocument()
    })

    it('start from what the referrer saved', async () => {
      signInAs(['candidate', 'referrer'])
      serve(MY_PROFILE)
      renderPage()

      expect(await screen.findByLabelText('Job title')).toHaveValue('Senior Software Engineer')
      expect(screen.getByLabelText('Team')).toHaveValue('Payments')
      expect(screen.getByRole('button', { name: 'Backend' })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(screen.getByText('Accept requests from any verified candidate')).toBeInTheDocument()
    })

    it('keep the candidate sections for someone who is also a candidate', async () => {
      signInAs(['candidate', 'referrer'])
      serve(MY_PROFILE)
      renderPage()

      await screen.findByRole('heading', { name: 'Referrer settings' })
      expect(screen.getByRole('heading', { name: 'Skills' })).toBeInTheDocument()
      expect(screen.getByRole('heading', { name: 'Preferences' })).toBeInTheDocument()
    })

    it('replace the candidate sections for a referrer-only user', async () => {
      signInAs(['referrer'])
      serve(MY_PROFILE)
      renderPage()

      await screen.findByRole('heading', { name: 'Referrer settings' })
      expect(screen.queryByRole('heading', { name: 'Skills' })).not.toBeInTheDocument()
      expect(screen.queryByRole('heading', { name: 'Preferences' })).not.toBeInTheDocument()
    })

    it('show the alumni toggle only with a verified university email', async () => {
      signInAs(['referrer'])
      serve(
        { ...MY_PROFILE, university: 'Lahore University of Management Sciences (LUMS)' },
        { ...NOT_VERIFIED, university_email: { email: 'rohan@lums.edu.pk' } },
      )
      renderPage()

      expect(await screen.findByText('Accept requests from LUMS alumni')).toBeInTheDocument()
    })

    it('are saved with the rest of the profile', async () => {
      signInAs(['referrer'])
      const patches = serve(MY_PROFILE)
      renderPage()

      const title = await screen.findByLabelText('Job title')
      await userEvent.clear(title)
      await userEvent.type(title, 'Staff Engineer')
      await userEvent.click(screen.getByText('10'))
      await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

      expect(await screen.findByText('Profile screen')).toBeInTheDocument()
      expect(patches[0]).toMatchObject({
        job_title: 'Staff Engineer',
        team: 'Payments',
        referral_teams: ['backend'],
        monthly_referral_limit: 10,
      })
    })

    it('require a job title', async () => {
      signInAs(['referrer'])
      const patches = serve(MY_PROFILE)
      renderPage()

      await userEvent.clear(await screen.findByLabelText('Job title'))
      await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

      expect(await screen.findByText('Enter your job title')).toBeInTheDocument()
      expect(patches).toHaveLength(0)
    })
  })

  it('offers a retry when the profile cannot be loaded', async () => {
    let attempts = 0
    fakeNetwork((config) => {
      attempts += 1
      if (attempts === 1) throw unprocessable(config, 'down')
      return ok(config, MY_PROFILE)
    })
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Retry' }))

    await waitFor(() => expect(screen.getByLabelText('Headline')).toBeInTheDocument())
  })
})

describe('EditProfilePage - leaving, CV and emails', () => {
  beforeEach(() => signInAs(['candidate']))

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null, accessToken: null })
  })

  it('leaves at once when nothing was changed', async () => {
    serve(MY_PROFILE)
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }))

    expect(await screen.findByText('Profile screen')).toBeInTheDocument()
  })

  it('asks before leaving with unsaved changes, and stays when asked to', async () => {
    serve(MY_PROFILE)
    renderPage()

    await userEvent.type(await screen.findByLabelText('Headline'), ' and more')
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(await screen.findByRole('dialog', { name: 'Leave without saving?' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Stay' }))
    expect(screen.queryByText('Profile screen')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    // The first dialog may still be fading out: answer the newest one.
    const leave = await screen.findAllByRole('button', { name: 'Leave' })
    await userEvent.click(leave.at(-1))
    expect(await screen.findByText('Profile screen')).toBeInTheDocument()
  })

  it('offers the CV upload to a candidate', async () => {
    serve(MY_PROFILE)
    renderPage()
    expect(await screen.findByRole('heading', { name: 'CV' })).toBeInTheDocument()
    expect(screen.getByText('Drop your CV here, or click to choose')).toBeInTheDocument()
  })

  it('verifies the sign-up email with a code', async () => {
    const status = { ...NOT_VERIFIED, email_verified: false }
    const sent = []
    fakeNetwork((config) => {
      if (config.method === 'post') {
        const body = JSON.parse(config.data)
        sent.push({ url: config.url, body })
        if (config.url.endsWith('/confirm')) status.email_verified = true
        return ok(config, {})
      }
      return ok(config, config.url.includes('/verification/') ? { ...status } : MY_PROFILE)
    })
    renderPage()

    expect(await screen.findByText(/is not verified yet/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Send a code' }))
    const group = await screen.findByRole('group', { name: 'Sign-up email verification code' })
    await userEvent.type(within(group).getAllByRole('textbox')[0], '123456')

    expect(await screen.findByText('Your email is verified')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText(/is not verified yet/)).not.toBeInTheDocument())
    expect(screen.getByText('rohan@example.com')).toBeInTheDocument()
    expect(sent.map((request) => request.body)).toEqual([
      { email: 'rohan@example.com', kind: 'account' },
      { email: 'rohan@example.com', kind: 'account', code: '123456' },
    ])
  })

  it('asks for the university first before a university email can be verified', async () => {
    serve(MY_PROFILE)
    renderPage()

    expect(
      await screen.findByText('Add your university in the Profile section first.'),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Work email')).toBeInTheDocument()
  })
})

describe('EditProfilePage - referrer-only', () => {
  beforeEach(() => signInAs(['referrer']))

  afterEach(() => {
    restoreNetwork()
    useAuthStore.setState({ user: null, accessToken: null })
  })

  it('has no CV section', async () => {
    serve(MY_PROFILE)
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Verify your emails' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'CV' })).not.toBeInTheDocument()
  })
})
