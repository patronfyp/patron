import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { useAuthStore } from '@/features/auth'
import { fakeNetwork, ok, restoreNetwork } from '@/test/fakeNetwork'

import JobsBoardPage from './JobsBoardPage'

const card = (id, title, extra = {}) => ({
  id,
  title,
  location: 'Lahore',
  work_mode: 'hybrid',
  job_type: 'full_time',
  level: 'mid',
  salary_min: 450_000,
  salary_max: 600_000,
  openings: 1,
  skills: ['React', 'FastAPI'],
  published_at: new Date().toISOString(),
  expires_at: '2027-01-01T00:00:00Z',
  company: { id: 'c-1', name: 'Garner', domain: 'garner.com', logo_url: null },
  saved: false,
  status: 'open',
  ...extra,
})

/** The URL axios would send, so tests can read repeated params. */
function sentParams(config) {
  return new URLSearchParams(
    Object.entries(config.params ?? {}).flatMap(([key, value]) =>
      (Array.isArray(value) ? value : [value]).map((item) => [key, String(item)]),
    ),
  )
}

/** A fake API: the board filters by q and work_mode, pages, and saves. */
function setup({ jobs = [], forYouJobs = [], saved = [], failSave = false } = {}) {
  const calls = []
  fakeNetwork((config) => {
    calls.push({ method: config.method, url: config.url, params: sentParams(config) })
    if (config.url === '/api/v1/jobs' && config.method === 'get') {
      const params = sentParams(config)
      if (params.get('for_you') === 'true') {
        return ok(config, { items: forYouJobs, total: forYouJobs.length })
      }
      const q = params.get('q')?.toLowerCase()
      const modes = params.getAll('work_mode')
      const matching = jobs.filter(
        (job) =>
          (!q || job.title.toLowerCase().includes(q)) &&
          (!modes.length || modes.includes(job.work_mode)),
      )
      const offset = Number(params.get('offset') ?? 0)
      const limit = Number(params.get('limit') ?? 20)
      return ok(config, { items: matching.slice(offset, offset + limit), total: matching.length })
    }
    if (config.url === '/api/v1/jobs/saved')
      return ok(config, { items: saved, total: saved.length })
    if (config.url.endsWith('/save')) {
      if (failSave) {
        const error = new Error('Server error')
        error.response = { status: 500, data: {} }
        throw error
      }
      return { data: null, status: 204, statusText: 'No Content', headers: {}, config }
    }
    return ok(config, {})
  })
  return calls
}

function renderPage(path = '/jobs') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <AntApp>
        <MemoryRouter initialEntries={[path]}>
          <JobsBoardPage />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  )
}

describe('JobsBoardPage', () => {
  afterEach(() => restoreNetwork())

  it('shows each job as a card with real fields only', async () => {
    setup({ jobs: [card('j-1', 'Software Engineer III')] })
    renderPage()

    const article = (await screen.findByText('Software Engineer III')).closest('article')
    const company = within(article).getByRole('link', { name: 'Garner' })
    expect(company).toHaveAttribute('href', '/companies/c-1')
    expect(company.closest('p')).toHaveTextContent('Garner · Lahore · Hybrid')
    expect(within(article).getByText('Full-time')).toBeInTheDocument()
    expect(within(article).getByText('PKR 450–600k')).toBeInTheDocument()
    expect(within(article).getByText('Mid-level')).toBeInTheDocument()
    expect(within(article).getByText('React')).toBeInTheDocument()
    expect(within(article).getByText('Posted today')).toBeInTheDocument()
    expect(screen.getByText('1 open role')).toBeInTheDocument()
    expect(screen.queryByText(/Match/)).not.toBeInTheDocument()
  })

  it('shows the Match pill only when the backend has a real score', async () => {
    setup({
      jobs: [
        card('j-1', 'Software Engineer III', { match: 82 }),
        card('j-2', 'Product Designer', { match: null }),
      ],
    })
    renderPage()

    const withScore = (await screen.findByText('Software Engineer III')).closest('article')
    expect(within(withScore).getByText('82% match')).toBeInTheDocument()
    const withoutScore = screen.getByText('Product Designer').closest('article')
    expect(within(withoutScore).queryByText(/match/)).not.toBeInTheDocument()
  })

  it('searches once typing pauses', async () => {
    const calls = setup({
      jobs: [card('j-1', 'Backend Engineer'), card('j-2', 'Product Designer')],
    })
    renderPage()
    await screen.findByText('Product Designer')

    await userEvent.type(screen.getByLabelText('Search roles, companies or skills'), 'backend')

    await waitFor(() => expect(screen.queryByText('Product Designer')).not.toBeInTheDocument())
    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    const searches = calls.filter((call) => call.params.has('q'))
    // One request for the whole word, not one per letter.
    expect(searches.map((call) => call.params.get('q'))).toEqual(['backend'])
  })

  it('filters by several work modes at once and shows them as a chip', async () => {
    const calls = setup({
      jobs: [
        card('j-1', 'Remote role', { work_mode: 'remote' }),
        card('j-2', 'On-site role', { work_mode: 'on_site' }),
        card('j-3', 'Hybrid role', { work_mode: 'hybrid' }),
      ],
    })
    renderPage()
    await screen.findByText('On-site role')

    await userEvent.click(screen.getByRole('checkbox', { name: 'Remote' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Hybrid' }))

    await waitFor(() => expect(screen.queryByText('On-site role')).not.toBeInTheDocument())
    expect(await screen.findByText('Remote role')).toBeInTheDocument()
    expect(screen.getByText('Hybrid role')).toBeInTheDocument()
    const last = calls.filter((call) => call.url === '/api/v1/jobs').at(-1)
    expect(last.params.getAll('work_mode')).toEqual(['hybrid', 'remote'])

    await userEvent.click(screen.getByRole('button', { name: 'Remove filter Hybrid, Remote' }))

    expect(await screen.findByText('On-site role')).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Remote' })).not.toBeChecked()
  })

  it('reads filters from the address bar', async () => {
    const calls = setup({ jobs: [card('j-1', 'Remote role', { work_mode: 'remote' })] })
    renderPage('/jobs?work_mode=remote&level=senior&level=wizard')

    await screen.findByText('Remote role')
    expect(screen.getByRole('checkbox', { name: 'Remote' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Senior' })).toBeChecked()
    // An unknown value is dropped, not sent.
    expect(calls[0].params.getAll('level')).toEqual(['senior'])
  })

  it('says so when nothing matches', async () => {
    setup({ jobs: [card('j-1', 'Hybrid role')] })
    renderPage('/jobs?work_mode=remote')

    expect(await screen.findByText(/No open jobs match these filters/)).toBeInTheDocument()
  })

  it('saves a job at once and keeps it saved', async () => {
    const calls = setup({ jobs: [card('j-1', 'Backend Engineer')] })
    renderPage()

    const bookmark = await screen.findByRole('button', { name: 'Save Backend Engineer' })
    await userEvent.click(bookmark)

    expect(screen.getByRole('button', { name: 'Unsave Backend Engineer' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await waitFor(() =>
      expect(calls.some((c) => c.method === 'put' && c.url === '/api/v1/jobs/j-1/save')).toBe(true),
    )
  })

  it('flips the bookmark back if saving fails', async () => {
    setup({ jobs: [card('j-1', 'Backend Engineer')], failSave: true })
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Save Backend Engineer' }))

    expect(await screen.findByText('Could not save this job.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save Backend Engineer' })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
  })

  it('shows saved jobs, closed ones marked', async () => {
    setup({
      saved: [
        card('j-1', 'Still open', { saved: true }),
        card('j-2', 'Gone now', { saved: true, status: 'closed' }),
      ],
    })
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Saved' }))

    expect(await screen.findByRole('heading', { name: 'Saved jobs' })).toBeInTheDocument()
    const closed = (await screen.findByText('Gone now')).closest('article')
    expect(within(closed).getByText('Closed')).toBeInTheDocument()
    expect(screen.getByText('2 saved')).toBeInTheDocument()
    expect(screen.queryByRole('complementary', { name: 'Filters' })).not.toBeInTheDocument()
  })

  describe('For you', () => {
    afterEach(() => useAuthStore.setState({ user: null }))

    const signIn = (roles) => useAuthStore.setState({ user: { id: 'u-1', roles } })
    const forYouCall = (calls) =>
      calls.find((call) => call.url === '/api/v1/jobs' && call.params.get('for_you') === 'true')

    it('offers it to a candidate, and asks the backend for the jobs that fit', async () => {
      signIn(['candidate'])
      const calls = setup({
        jobs: [card('j-1', 'Other role')],
        forYouJobs: [card('j-2', 'Best fit role', { match: 91 })],
      })
      renderPage()
      await screen.findByText('Other role')

      await userEvent.click(screen.getByRole('button', { name: 'For you' }))

      expect(await screen.findByText('Best fit role')).toBeInTheDocument()
      expect(screen.queryByText('Other role')).not.toBeInTheDocument()
      expect(screen.getByText('1 job for you')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'For you' })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(forYouCall(calls)).toBeDefined()
    })

    it('opens from the link on the home page, and keeps the filters', async () => {
      signIn(['candidate'])
      const calls = setup({ forYouJobs: [card('j-2', 'Best fit role')] })
      renderPage('/jobs?view=for_you&work_mode=remote')

      expect(await screen.findByText('Best fit role')).toBeInTheDocument()

      expect(forYouCall(calls).params.getAll('work_mode')).toEqual(['remote'])
    })

    it('points to the profile when no job fits yet', async () => {
      signIn(['candidate'])
      setup()
      renderPage('/jobs?view=for_you')

      const link = await screen.findByRole('link', { name: 'Add skills to your profile' })

      expect(link).toHaveAttribute('href', '/profile/edit')
    })

    it('is not offered to someone with no skills to match, such as a recruiter', async () => {
      signIn(['recruiter'])
      const calls = setup({ jobs: [card('j-1', 'Other role')] })
      renderPage('/jobs?view=for_you')

      expect(await screen.findByText('Other role')).toBeInTheDocument()

      expect(screen.queryByRole('button', { name: 'For you' })).not.toBeInTheDocument()
      expect(forYouCall(calls)).toBeUndefined()
    })
  })

  it('loads more a page at a time', async () => {
    setup({ jobs: Array.from({ length: 23 }, (_, index) => card(`j-${index}`, `Role ${index}`)) })
    renderPage()
    await screen.findByText('Role 19')
    expect(screen.queryByText('Role 20')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Load more' }))

    expect(await screen.findByText('Role 22')).toBeInTheDocument()
  })
})
