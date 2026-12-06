import { Button, Switch } from 'antd'

import { moveSection, orderedSections, SECTIONS, toggleSection } from '../lib/cvLayout'

import styles from './SectionsPanel.module.css'

const LABELS = Object.fromEntries(SECTIONS.map(({ key, label }) => [key, label]))

/**
 * Which sections the CV shows, and in what order. Buttons rather than
 * dragging, so it works from the keyboard and on a phone. Used inside a
 * Form.Item named "layout", which passes `value` and `onChange`.
 *
 * @param {{
 *   value?: { order: string[], hidden: string[] },
 *   onChange?: (layout: { order: string[], hidden: string[] }) => void,
 * }} props
 */
function SectionsPanel({ value, onChange }) {
  const order = orderedSections(value)
  const hidden = value?.hidden ?? []
  const change = (next) => onChange?.({ order: orderedSections(next), hidden: next.hidden ?? [] })

  return (
    <ol className={styles.list}>
      {order.map((key, index) => {
        const shown = !hidden.includes(key)
        return (
          <li key={key} className={styles.row}>
            <span className={shown ? styles.name : `${styles.name} ${styles.off}`}>
              {LABELS[key]}
            </span>
            <span className={styles.controls}>
              <Button
                size="small"
                type="text"
                aria-label={`Move ${LABELS[key]} up`}
                disabled={index === 0}
                onClick={() => change(moveSection(value, key, -1))}
              >
                ↑
              </Button>
              <Button
                size="small"
                type="text"
                aria-label={`Move ${LABELS[key]} down`}
                disabled={index === order.length - 1}
                onClick={() => change(moveSection(value, key, 1))}
              >
                ↓
              </Button>
              <Switch
                size="small"
                checked={shown}
                aria-label={`Show ${LABELS[key]}`}
                onChange={() => change(toggleSection(value, key))}
              />
            </span>
          </li>
        )
      })}
    </ol>
  )
}

export default SectionsPanel
