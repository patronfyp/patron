import { useState } from 'react'

import { scrollToSection } from '../lib/portfolio'

import styles from './SectionTabs.module.css'

/** Pills that jump to a section of the profile. */
function SectionTabs({ tabs }) {
  const [active, setActive] = useState('overview')

  const open = (id) => {
    setActive(id)
    scrollToSection(id)
  }

  return (
    <nav aria-label="Profile sections">
      <ul className={styles.tabs}>
        {tabs.map((tab) => (
          <li key={tab.id}>
            <button
              type="button"
              className={`${styles.tab} ${active === tab.id ? styles.active : ''}`}
              aria-current={active === tab.id ? 'true' : undefined}
              onClick={() => open(tab.id)}
            >
              {tab.label}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}

export default SectionTabs
