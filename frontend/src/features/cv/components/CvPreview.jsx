import { useLayoutEffect, useRef, useState } from 'react'

import { MAX_PAGES, PAGE, pageCount, SECTIONS, visibleSections } from '../lib/cvLayout'
import { ENTRY_SECTIONS } from '../lib/cvLimits'

import styles from './CvPreview.module.css'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const HEADINGS = Object.fromEntries(SECTIONS.map(({ key, label }) => [key, label]))
const RELATIONSHIPS = {
  professional: 'Professional connection',
  alumni: 'Fellow alumni',
  both: 'Colleague and fellow alumni',
}

const month = (value) => {
  if (!value) return ''
  return value.length === 7 ? `${MONTHS[Number(value.slice(5)) - 1]} ${value.slice(0, 4)}` : value
}

/** "Mar 2023 – Present", as the PDF prints it. */
function when(entry) {
  const start = month(entry.start)
  const end = entry.current ? 'Present' : month(entry.end)
  return start && end ? `${start} – ${end}` : start || end
}

function Bullets({ items }) {
  const shown = items.filter(Boolean)
  if (shown.length === 0) return null
  return (
    <ul className={styles.bullets}>
      {shown.map((item, index) => (
        <li key={`${index}-${item}`}>{item}</li>
      ))}
    </ul>
  )
}

/**
 * Entries of one kind. A verified mark shows only while the entry still says
 * what was saved (the server worked the mark out for the saved content); an
 * edited entry has to be saved before it can be verified.
 */
function Entries({ entries, marks = [], saved = [] }) {
  return entries.map((entry, index) => {
    if (!(entry.title || entry.organisation || entry.bullets.length)) return null
    const mark = saved[index]?.organisation === entry.organisation ? marks[index] : null
    const name = [entry.title, entry.organisation].filter(Boolean).join(', ')
    return (
      <div key={index} className={styles.entry}>
        <div className={styles.entryRow}>
          <b>
            {name}
            {mark ? <span className={styles.mark}> ✓ Verified · {mark.domain}</span> : null}
          </b>
          <span className={styles.when}>{when(entry)}</span>
        </div>
        {entry.location ? <p className={styles.where}>{entry.location}</p> : null}
        <Bullets items={entry.bullets} />
      </div>
    )
  })
}

/** One section's block, or nothing when it has nothing to print. */
function Block({ section, data, marks, saved, recommendations }) {
  let body = null
  if (section === 'summary' && data.summary) body = <p>{data.summary}</p>
  else if (section === 'skills' && data.skills.length) body = <p>{data.skills.join(', ')}</p>
  else if (section === 'languages' && data.languages.length) {
    body = (
      <p>
        {data.languages
          .map((item) => (item.level ? `${item.name} (${item.level})` : item.name))
          .join(', ')}
      </p>
    )
  } else if (section === 'recommendations' && recommendations.length) {
    body = recommendations.map((item) => (
      <div key={item.id}>
        <p className={styles.quote}>“{item.recommendation}”</p>
        <p className={styles.by}>
          —{' '}
          {[item.recommender.full_name, RELATIONSHIPS[item.relationship], 'on Patron']
            .filter(Boolean)
            .join(', ')}
        </p>
      </div>
    ))
  } else if (section === 'custom') {
    return data.custom
      .filter((item) => item.heading)
      .map((item, index) => (
        <section key={`${index}-${item.heading}`}>
          <h2 className={styles.heading}>{item.heading}</h2>
          <Bullets items={item.bullets} />
        </section>
      ))
  } else if (ENTRY_SECTIONS[section]) {
    const entries = (
      <Entries entries={data[section]} marks={marks?.[section]} saved={saved?.[section]} />
    )
    body = data[section].some((e) => e.title || e.organisation || e.bullets.length) ? entries : null
  }
  if (!body) return null
  return (
    <section>
      <h2 className={styles.heading}>{HEADINGS[section]}</h2>
      {body}
    </section>
  )
}

/**
 * The CV as it will print, on A4 pages, in its template. It follows the PDF's
 * markup (backend `cvs/pdf.py`): the same sections in the same order, hidden
 * ones left out, the same text. Page breaks are marked where an A4 page would
 * end; the PDF engine decides exactly where it cuts, so a line near a break
 * may land a little differently.
 *
 * @param {object} props
 * @param {import('../api/cv.api').CvData} props.data - the content to show, edited or saved
 * @param {'classic' | 'modern' | 'compact'} props.template
 * @param {import('../api/cv.api').Cv['marks']} [props.marks] - worked out for `saved`
 * @param {import('../api/cv.api').CvData} [props.saved] - the last saved content
 * @param {object[]} [props.recommendations] - the chosen ones still submitted
 */
function CvPreview({ data, template, marks, saved, recommendations = [] }) {
  const contentRef = useRef(null)
  const frameRef = useRef(null)
  const [height, setHeight] = useState(0)
  const [zoom, setZoom] = useState(1)

  // How tall the content is, to know how many pages it runs to; and how wide
  // the pane is, to fit the A4 width into it.
  useLayoutEffect(() => {
    const content = contentRef.current
    const frame = frameRef.current
    const measure = () => {
      setHeight(content.scrollHeight)
      const room = frame.clientWidth
      setZoom(room > 0 ? Math.min(1, room / PAGE.width) : 1)
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(measure)
    observer.observe(content)
    observer.observe(frame)
    return () => observer.disconnect()
  }, [])

  const pages = pageCount(height, template)
  const basics = data.basics
  const contact = [basics.city, basics.email, basics.phone, ...basics.links].filter(Boolean)

  return (
    <div className={styles.preview}>
      <p
        className={pages > MAX_PAGES ? `${styles.pages} ${styles.tooLong}` : styles.pages}
        role={pages > MAX_PAGES ? 'alert' : undefined}
      >
        {pages > MAX_PAGES
          ? `${pages} pages. The PDF allows ${MAX_PAGES}: shorten the CV, or try Compact.`
          : `${pages} ${pages === 1 ? 'page' : 'pages'}`}
      </p>
      <div ref={frameRef} className={styles.frame}>
        <div
          className={`${styles.paper} ${styles[template] ?? styles.classic}`}
          style={{ zoom, minHeight: pages * PAGE.height }}
          aria-label="CV preview"
          role="document"
        >
          {Array.from({ length: pages - 1 }, (_, index) => (
            <span
              key={index}
              className={styles.pageBreak}
              style={{ top: (index + 1) * PAGE.height }}
              aria-hidden="true"
            >
              Page {index + 2}
            </span>
          ))}
          <div ref={contentRef} className={styles.content}>
            <h1 className={styles.name}>{basics.full_name}</h1>
            {basics.headline ? <p className={styles.headline}>{basics.headline}</p> : null}
            {contact.length ? <p className={styles.contact}>{contact.join(' · ')}</p> : null}
            {visibleSections(data.layout).map((section) => (
              <Block
                key={section}
                section={section}
                data={data}
                marks={marks}
                saved={saved}
                recommendations={recommendations}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default CvPreview
