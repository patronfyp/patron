import { Select } from 'antd'

import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import Icon from '@/shared/components/Icon/Icon'

import { joinMonth, splitMonth } from '../lib/cvForm'

import styles from './MonthInput.module.css'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const MONTH_OPTIONS = MONTHS.map((label, index) => ({ value: index + 1, label }))
const THIS_YEAR = new Date().getFullYear()
const YEAR_OPTIONS = Array.from({ length: 61 }, (_, index) => THIS_YEAR + 5 - index).map(
  (year) => ({ value: year, label: String(year) }),
)

/**
 * A month and year, or a year alone: "2024-03" or "2024", as the API wants.
 * The month is optional because a degree is often known only by its year.
 * Used inside a Form.Item, which passes `value` and `onChange`.
 *
 * @param {{ value?: string | null, onChange?: (value: string | null) => void, label: string, disabled?: boolean }} props
 */
function MonthInput({ value, onChange, label, disabled }) {
  const { year, month } = splitMonth(value)
  const change = (next) => onChange?.(joinMonth({ year, month, ...next }))
  const suffix = <Icon src={chevronDownIcon} className={styles.icon} />

  return (
    <div className={styles.row}>
      <Select
        aria-label={`${label} month`}
        className={styles.month}
        placeholder="Month"
        options={MONTH_OPTIONS}
        value={month}
        onChange={(next) => change({ month: next ?? null })}
        allowClear
        disabled={disabled || !year}
        suffixIcon={suffix}
      />
      <Select
        aria-label={`${label} year`}
        className={styles.year}
        placeholder="Year"
        options={YEAR_OPTIONS}
        value={year}
        onChange={(next) => change({ year: next ?? null, month: next ? month : null })}
        allowClear
        showSearch
        disabled={disabled}
        suffixIcon={suffix}
      />
    </div>
  )
}

export default MonthInput
