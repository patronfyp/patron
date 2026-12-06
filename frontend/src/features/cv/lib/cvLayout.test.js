import { describe, expect, it } from 'vitest'

import {
  moveSection,
  orderedSections,
  pageCount,
  SECTIONS,
  toggleSection,
  visibleSections,
} from './cvLayout'

const DEFAULT = SECTIONS.map((section) => section.key)

describe('cvLayout', () => {
  it('keeps the saved order and adds any section it leaves out', () => {
    expect(orderedSections({ order: ['skills', 'summary'] }).slice(0, 2)).toEqual([
      'skills',
      'summary',
    ])
    expect(orderedSections({ order: ['skills', 'summary'] })).toHaveLength(DEFAULT.length)
    expect(orderedSections(undefined)).toEqual(DEFAULT)
  })

  it('ignores a repeated or unknown section', () => {
    const order = orderedSections({ order: ['skills', 'skills', 'hobbies', 'summary'] })

    expect(order.filter((key) => key === 'skills')).toHaveLength(1)
    expect(order).not.toContain('hobbies')
  })

  it('moves a section one place, and stops at the ends', () => {
    const layout = { order: DEFAULT, hidden: [] }

    expect(moveSection(layout, 'education', -1).order.slice(0, 3)).toEqual([
      'summary',
      'education',
      'experience',
    ])
    expect(moveSection(layout, 'summary', -1).order).toEqual(DEFAULT)
    expect(moveSection(layout, 'recommendations', 1).order).toEqual(DEFAULT)
  })

  it('moving never changes what is hidden', () => {
    const moved = moveSection({ order: DEFAULT, hidden: ['skills'] }, 'skills', 1)

    expect(moved.hidden).toEqual(['skills'])
  })

  it('hides and shows a section', () => {
    const hidden = toggleSection({ order: DEFAULT, hidden: [] }, 'skills')

    expect(hidden.hidden).toEqual(['skills'])
    expect(toggleSection(hidden, 'skills').hidden).toEqual([])
  })

  it('lists only the visible sections, in order', () => {
    const layout = { order: ['skills', 'summary'], hidden: ['summary'] }

    expect(visibleSections(layout)[0]).toBe('skills')
    expect(visibleSections(layout)).not.toContain('summary')
  })

  it('counts A4 pages from the content height, with each template’s margin', () => {
    expect(pageCount(0)).toBe(1)
    expect(pageCount(1003)).toBe(1)
    expect(pageCount(1004)).toBe(2)
    expect(pageCount(3009)).toBe(3)
    // Compact has smaller margins, so more fits on a page.
    expect(pageCount(1030, 'compact')).toBe(1)
    expect(pageCount(1030, 'classic')).toBe(2)
  })
})
