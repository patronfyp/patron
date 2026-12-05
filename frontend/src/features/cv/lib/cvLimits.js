/** The backend's limits (backend/app/modules/cvs/schemas.py, ADR 0030). */
export const CV_LIMITS = {
  cvs: 5,
  name: 60,
  fullName: 100,
  headline: 120,
  city: 100,
  email: 254,
  phone: 30,
  links: 5,
  link: 200,
  summary: 1000,
  entries: 20,
  title: 150,
  organisation: 200,
  location: 100,
  bullets: 12,
  bullet: 300,
  skills: 50,
  skill: 40,
  languages: 10,
  language: 40,
  custom: 5,
  customHeading: 60,
}

/** The three looks a CV can have. All are one column with no images, for hiring systems. */
export const CV_TEMPLATES = [
  { value: 'classic', label: 'Classic', description: 'Serif, centred heading. Suits any role.' },
  { value: 'modern', label: 'Modern', description: 'Clean sans-serif with green headings.' },
  { value: 'compact', label: 'Compact', description: 'Smaller type, more on each page.' },
]

/** The kinds of entry list, and what their fields are called. */
export const ENTRY_SECTIONS = {
  experience: { title: 'Experience', item: 'role', titleLabel: 'Job title', orgLabel: 'Company' },
  education: { title: 'Education', item: 'degree', titleLabel: 'Degree', orgLabel: 'Institution' },
  projects: {
    title: 'Projects',
    item: 'project',
    titleLabel: 'Project',
    orgLabel: 'For (optional)',
  },
  certifications: {
    title: 'Certifications',
    item: 'certificate',
    titleLabel: 'Certificate',
    orgLabel: 'Issued by',
  },
}
