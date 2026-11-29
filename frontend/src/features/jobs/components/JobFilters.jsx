import { useRef, useState } from 'react'

import { Checkbox, Input, InputNumber, Select } from 'antd'

import { FILTER_GROUPS } from '../lib/boardFilters'

import styles from './JobFilters.module.css'

// Wait for a pause in typing before filtering.
export const TYPING_DELAY_MS = 300

/** `onSettled(value)` once the value stops changing for TYPING_DELAY_MS. */
function useSettled(onSettled) {
  const timer = useRef(null)
  return (value) => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => onSettled(value), TYPING_DELAY_MS)
  }
}

/**
 * The Filters panel (Figma 10:626) with what the data has: work mode, level
 * and job type as checkboxes, then location, minimum salary and skills.
 * Figma's "Referral available" and "Minimum match" join with referrals and
 * matching. Remount it (a new `key`) when filters are cleared from outside.
 *
 * @param {object} props
 * @param {typeof import('../lib/boardFilters').NO_FILTERS} props.filters
 * @param {(changes: object) => void} props.onChange
 * @param {() => void} props.onReset
 */
function JobFilters({ filters, onChange, onReset }) {
  const [location, setLocation] = useState(filters.location)
  const settleLocation = useSettled((value) => onChange({ location: value }))
  const settleSalary = useSettled((value) => onChange({ salary_min: value || null }))

  return (
    <aside className={styles.panel} aria-label="Filters">
      <div className={styles.head}>
        <h2 className={styles.title}>Filters</h2>
        <button type="button" className={styles.reset} onClick={onReset}>
          Reset
        </button>
      </div>

      {FILTER_GROUPS.map((group) => (
        <fieldset key={group.key} className={styles.group}>
          <legend className={styles.label}>{group.label}</legend>
          <Checkbox.Group
            className={styles.options}
            value={filters[group.key]}
            onChange={(values) => onChange({ [group.key]: values })}
            options={group.options.map(({ value, label }) => ({ value, label }))}
          />
        </fieldset>
      ))}

      <div className={styles.group}>
        <label htmlFor="filter-location" className={styles.label}>
          Location
        </label>
        <Input
          id="filter-location"
          placeholder="e.g. Lahore"
          maxLength={100}
          value={location}
          onChange={(event) => {
            setLocation(event.target.value)
            settleLocation(event.target.value)
          }}
          allowClear
        />
      </div>

      <div className={styles.group}>
        <label htmlFor="filter-salary" className={styles.label}>
          Minimum salary (PKR a month)
        </label>
        <InputNumber
          id="filter-salary"
          className={styles.number}
          min={0}
          max={10_000_000}
          step={10_000}
          placeholder="Any"
          defaultValue={filters.salary_min}
          onChange={settleSalary}
        />
      </div>

      <div className={styles.group}>
        <label htmlFor="filter-skills" className={styles.label}>
          Skills
        </label>
        <Select
          id="filter-skills"
          mode="tags"
          open={false}
          placeholder="Any of these, e.g. Python"
          value={filters.skills}
          onChange={(values) =>
            onChange({
              skills: values
                .map((skill) => skill.trim())
                .filter(Boolean)
                .slice(0, 10),
            })
          }
        />
      </div>
    </aside>
  )
}

export default JobFilters
