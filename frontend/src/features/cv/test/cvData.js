/** A saved CV as the API returns it, for the page tests. */
export const blankData = () => ({
  basics: { full_name: '', headline: '', city: '', email: '', phone: '', links: [] },
  summary: '',
  experience: [],
  education: [],
  skills: [],
  projects: [],
  certifications: [],
  languages: [],
  custom: [],
  recommendations: [],
  layout: {
    order: [
      'summary',
      'experience',
      'education',
      'skills',
      'projects',
      'certifications',
      'languages',
      'custom',
      'recommendations',
    ],
    hidden: [],
  },
})

export const savedCv = (extra = {}) => ({
  id: 'cv-1',
  name: 'Backend CV',
  template: 'classic',
  is_default: true,
  version: 1,
  updated_at: '2026-12-05T10:00:00Z',
  created_at: '2026-12-05T10:00:00Z',
  data: {
    ...blankData(),
    basics: {
      full_name: 'Ali Khan',
      headline: 'Backend developer',
      city: 'Lahore',
      email: 'ali@example.com',
      phone: '',
      links: [],
    },
    summary: 'I build APIs.',
    education: [
      {
        title: 'BSc Computer Science',
        organisation: 'Lahore University of Management Sciences (LUMS)',
        location: '',
        start: null,
        end: '2024',
        current: false,
        bullets: [],
      },
    ],
    skills: ['Python'],
  },
  marks: { education: [{ domain: 'lums.edu.pk' }], experience: [] },
  recommendations: [],
  ...extra,
})
