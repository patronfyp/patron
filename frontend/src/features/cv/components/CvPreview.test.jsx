import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { blankData, savedCv } from '../test/cvData'

import CvPreview from './CvPreview'

const entry = (extra) => ({
  title: '',
  organisation: '',
  location: '',
  start: null,
  end: null,
  current: false,
  bullets: [],
  ...extra,
})

const data = (extra = {}) => ({ ...savedCv().data, ...extra })

function show(props = {}) {
  render(<CvPreview data={data()} template="classic" {...props} />)
  return within(screen.getByRole('document', { name: 'CV preview' }))
}

const headings = (paper) => paper.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)

afterEach(() => {
  delete HTMLElement.prototype.scrollHeight
})

describe('CvPreview', () => {
  it('prints the heading, contact line, summary and skills', () => {
    const paper = show({
      data: data({
        skills: ['Python', 'FastAPI'],
        basics: { ...data().basics, links: ['github.com/ali'] },
      }),
    })

    expect(paper.getByRole('heading', { level: 1 })).toHaveTextContent('Ali Khan')
    expect(paper.getByText('Backend developer')).toBeInTheDocument()
    expect(paper.getByText('Lahore · ali@example.com · github.com/ali')).toBeInTheDocument()
    expect(paper.getByText('I build APIs.')).toBeInTheDocument()
    expect(paper.getByText('Python, FastAPI')).toBeInTheDocument()
  })

  it('follows the layout’s order and leaves hidden sections out', () => {
    const paper = show({
      data: data({
        layout: { order: ['skills', 'summary', 'education'], hidden: ['education'] },
      }),
    })

    expect(headings(paper).slice(0, 2)).toEqual(['Skills', 'Summary'])
    expect(headings(paper)).not.toContain('Education')
  })

  it('leaves out sections and entries with nothing in them', () => {
    const paper = show({
      data: data({
        projects: [entry()],
        experience: [entry(), entry({ title: 'Engineer', organisation: 'Garner' })],
      }),
    })

    expect(headings(paper)).not.toContain('Projects')
    expect(paper.getAllByText('Engineer, Garner')).toHaveLength(1)
  })

  it('prints dates the way the PDF does', () => {
    const paper = show({
      data: data({
        experience: [entry({ title: 'Engineer', start: '2023-03', current: true })],
        education: [entry({ title: 'BSc', start: '2019', end: '2023-06' })],
      }),
    })

    expect(paper.getByText('Mar 2023 – Present')).toBeInTheDocument()
    expect(paper.getByText('2019 – Jun 2023')).toBeInTheDocument()
  })

  it('shows a verified mark only while the entry is as it was saved', () => {
    const saved = data()
    const marks = { education: [{ domain: 'lums.edu.pk' }], experience: [] }

    const { unmount } = render(
      <CvPreview data={saved} saved={saved} marks={marks} template="classic" />,
    )
    expect(screen.getByText(/Verified · lums\.edu\.pk/)).toBeInTheDocument()
    unmount()

    const edited = {
      ...saved,
      education: [{ ...saved.education[0], organisation: 'Harvard University' }],
    }
    render(<CvPreview data={edited} saved={saved} marks={marks} template="classic" />)
    expect(screen.queryByText(/Verified/)).not.toBeInTheDocument()
  })

  it('prints the chosen recommendations with who wrote them', () => {
    const paper = show({
      recommendations: [
        {
          id: 'r-1',
          recommender: { full_name: 'Sara' },
          relationship: 'alumni',
          recommendation: 'Ali shipped our payments API.',
        },
      ],
    })

    expect(headings(paper)).toContain('Recommendations')
    expect(paper.getByText('“Ali shipped our payments API.”')).toBeInTheDocument()
    expect(paper.getByText('— Sara, Fellow alumni, on Patron')).toBeInTheDocument()
  })

  it('prints each of the user’s own sections under its heading', () => {
    const paper = show({
      data: data({ custom: [{ heading: 'Volunteering', bullets: ['Taught coding'] }] }),
    })

    expect(headings(paper)).toContain('Volunteering')
    expect(paper.getByText('Taught coding')).toBeInTheDocument()
  })

  it('uses the template’s own look', () => {
    show({ template: 'modern' })

    expect(screen.getByRole('document').className).toMatch(/modern/)
  })

  it('says how many pages it runs to, and warns past the PDF’s three', () => {
    Object.defineProperty(HTMLElement.prototype, 'scrollHeight', {
      configurable: true,
      get: () => 2200,
    })
    const { unmount } = render(<CvPreview data={blankData()} template="classic" />)
    expect(screen.getByText('3 pages')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    unmount()

    Object.defineProperty(HTMLElement.prototype, 'scrollHeight', {
      configurable: true,
      get: () => 3100,
    })
    render(<CvPreview data={blankData()} template="classic" />)
    expect(screen.getByRole('alert')).toHaveTextContent('4 pages. The PDF allows 3')
  })
})
