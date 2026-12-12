import { Link } from 'react-router-dom'

import patronMark from '@/assets/brand/patron-mark.svg'
import arrowLeftIcon from '@/assets/icons/arrow-left.svg'
import Icon from '@/shared/components/Icon/Icon'

import styles from './LegalLayout.module.css'

/**
 * The shared chrome for `/terms` and `/privacy` (#223): a plain, public
 * article, readable whether or not you're signed in - no sidebar, since
 * someone reads these before they have an account.
 *
 * @param {object} props
 * @param {string} props.title
 * @param {string} props.updated
 * @param {import('react').ReactNode} props.children
 */
function LegalLayout({ title, updated, children }) {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Link to="/" className={styles.logo}>
          <img src={patronMark} width="22" height="22" alt="" />
          PATRON
        </Link>
        <Link to="/" className={styles.back}>
          <Icon src={arrowLeftIcon} size={14} />
          Back
        </Link>
      </header>
      <article className={styles.article}>
        <h1 className={styles.title}>{title}</h1>
        <p className={styles.updated}>Last updated {updated}</p>
        {children}
      </article>
    </div>
  )
}

export default LegalLayout
