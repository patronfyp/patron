/**
 * Which sections a CV shows and in what order (`data.layout`, ADR 0030), and
 * how its preview is paged. Pure functions, so they are easy to test.
 */

/** Every section, in the default order. `custom` is the user's own headings. */
export const SECTIONS = [
  { key: 'summary', label: 'Summary' },
  { key: 'experience', label: 'Experience' },
  { key: 'education', label: 'Education' },
  { key: 'skills', label: 'Skills' },
  { key: 'projects', label: 'Projects' },
  { key: 'certifications', label: 'Certifications' },
  { key: 'languages', label: 'Languages' },
  { key: 'custom', label: 'Other sections' },
  { key: 'recommendations', label: 'Recommendations' },
]

const KEYS = SECTIONS.map((section) => section.key)

/**
 * The order the CV is printed in: the saved order, then any section it
 * leaves out, as the server's PDF does. Never repeats or invents a section.
 *
 * @param {{ order?: string[] }} [layout]
 * @returns {string[]}
 */
export function orderedSections(layout) {
  const wanted = (layout?.order ?? []).filter((key) => KEYS.includes(key))
  return [...new Set([...wanted, ...KEYS])]
}

/** The layout with `key` moved one place up (-1) or down (+1). The end stays put. */
export function moveSection(layout, key, delta) {
  const order = orderedSections(layout)
  const from = order.indexOf(key)
  const to = from + delta
  if (from < 0 || to < 0 || to >= order.length) return { ...layout, order }
  const next = [...order]
  next.splice(to, 0, next.splice(from, 1)[0])
  return { ...layout, order: next }
}

/** The layout with `key` shown if it was hidden, hidden if it was shown. */
export function toggleSection(layout, key) {
  const hidden = layout?.hidden ?? []
  return {
    ...layout,
    hidden: hidden.includes(key) ? hidden.filter((item) => item !== key) : [...hidden, key],
  }
}

/** The sections to print, in order, without the hidden ones. */
export function visibleSections(layout) {
  const hidden = layout?.hidden ?? []
  return orderedSections(layout).filter((key) => !hidden.includes(key))
}

/** A4 at 96 dpi, with the 16 mm margin the PDF uses. */
export const PAGE = { width: 794, height: 1123, margin: 60 }

/** The most pages the PDF allows; longer is refused (backend `MAX_PDF_PAGES`). */
export const MAX_PAGES = 3

/** Each template's page margin in px: Compact uses 11 mm, the others 16 mm. */
export const TEMPLATE_MARGIN = { classic: 60, modern: 60, compact: 42 }

/** How many A4 pages a preview of this content height (px) runs to. */
export function pageCount(contentHeight, template = 'classic') {
  const room = PAGE.height - (TEMPLATE_MARGIN[template] ?? PAGE.margin) * 2
  return Math.max(1, Math.ceil(contentHeight / room))
}
