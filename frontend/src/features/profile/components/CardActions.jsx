import { ArrowRightOutlined, EllipsisOutlined } from '@ant-design/icons'
import { Button, Dropdown } from 'antd'
import { Link } from 'react-router-dom'

import styles from './Portfolio.module.css'

/**
 * The "⋯" on your own cards: where this card's content is edited.
 *
 * @param {object} props
 * @param {string} props.name - the card's, for the button's label
 * @param {Array<{ to: string, label: string }>} props.links
 */
export function EditMenu({ name, links }) {
  const items = links.map(({ to, label }) => ({ key: to, label: <Link to={to}>{label}</Link> }))

  return (
    <Dropdown trigger={['click']} menu={{ items }}>
      <Button type="text" size="small" aria-label={`${name} options`}>
        <EllipsisOutlined />
      </Button>
    </Dropdown>
  )
}

/** "View all" / "Show less" for a card that shows only its first few. */
export function ViewAll({ open, onToggle }) {
  return (
    <button type="button" className={styles.more} aria-expanded={open} onClick={onToggle}>
      {open ? 'Show less' : 'View all'} <ArrowRightOutlined aria-hidden="true" />
    </button>
  )
}

/** What an empty card says on your own profile, with where to fill it. */
export function AddPrompt({ children, to = '/cvs', action = 'Add it in the CV Builder' }) {
  return (
    <p className={styles.empty}>
      {children} <Link to={to}>{action}</Link>
    </p>
  )
}
