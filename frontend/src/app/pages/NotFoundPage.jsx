import { Button } from 'antd'
import { Link } from 'react-router-dom'

import styles from './StatusPage.module.css'

/** A made-up or old address inside the app: say so, and offer the way back. */
function NotFoundPage() {
  return (
    <section className={styles.page} aria-labelledby="not-found-title">
      <p className={styles.code}>404</p>
      <h1 id="not-found-title" className={styles.title}>
        This page doesn’t exist
      </h1>
      <p className={styles.body}>
        The link may be old, or the address mistyped. Nothing was changed.
      </p>
      <div className={styles.actions}>
        <Link to="/">
          <Button type="primary">Go to Overview</Button>
        </Link>
        <Link to="/jobs">
          <Button>Browse jobs</Button>
        </Link>
      </div>
    </section>
  )
}

export default NotFoundPage
