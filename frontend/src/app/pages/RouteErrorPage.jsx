import { Button } from 'antd'
import { isRouteErrorResponse, useRouteError } from 'react-router-dom'

import styles from './StatusPage.module.css'

/**
 * What any route shows when a page fails to render, instead of React Router's
 * developer screen. Full page and plain HTML on purpose: the app shell may be
 * what broke. The error goes to the console for whoever is debugging.
 */
function RouteErrorPage() {
  const error = useRouteError()
  const notFound = isRouteErrorResponse(error) && error.status === 404

  if (!notFound) console.error(error)

  return (
    <section className={`${styles.page} ${styles.full}`} aria-labelledby="route-error-title">
      <p className={styles.code}>{notFound ? '404' : 'Error'}</p>
      <h1 id="route-error-title" className={styles.title}>
        {notFound ? 'This page doesn’t exist' : 'Something went wrong on this page'}
      </h1>
      <p className={styles.body}>
        {notFound
          ? 'The link may be old, or the address mistyped.'
          : 'Reloading usually fixes it. If it keeps happening, tell us what you were doing.'}
      </p>
      <div className={styles.actions}>
        {notFound ? null : (
          <Button type="primary" onClick={() => window.location.reload()}>
            Reload
          </Button>
        )}
        {/* A plain link: a full load also resets whatever state broke. */}
        <a href="/">
          <Button type={notFound ? 'primary' : 'default'}>Go to Overview</Button>
        </a>
      </div>
    </section>
  )
}

export default RouteErrorPage
