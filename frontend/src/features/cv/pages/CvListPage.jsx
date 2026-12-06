import { useState } from 'react'

import { Alert, Button } from 'antd'
import { Link } from 'react-router-dom'

import fileIcon from '@/assets/icons/file-18.svg'
import plusIcon from '@/assets/icons/plus-12.svg'
import Icon from '@/shared/components/Icon/Icon'

import CvRowActions from '../components/CvRowActions'
import NewCvModal from '../components/NewCvModal'
import RenameCvModal from '../components/RenameCvModal'
import { useCvs } from '../hooks/useCvs'
import { CV_LIMITS, CV_TEMPLATES } from '../lib/cvLimits'

import styles from './CvListPage.module.css'

const TEMPLATE_LABELS = Object.fromEntries(CV_TEMPLATES.map(({ value, label }) => [value, label]))

const edited = (iso) =>
  new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })

/**
 * `/cvs` - my CVs, a way to start one (#172), and - per CV - rename,
 * duplicate, delete and set default (#173).
 */
function CvListPage() {
  const { data: cvs, isPending, isError, refetch } = useCvs()
  const [creating, setCreating] = useState(false)
  const [renaming, setRenaming] = useState(null)

  const full = (cvs?.length ?? 0) >= CV_LIMITS.cvs

  let body
  if (isPending) {
    body = <p className={styles.message}>Loading your CVs…</p>
  } else if (isError) {
    body = (
      <Alert
        type="error"
        showIcon
        title="Could not load your CVs."
        action={<Button onClick={() => refetch()}>Retry</Button>}
      />
    )
  } else if (cvs.length === 0) {
    body = (
      <p className={styles.message}>
        No CVs yet. Start one from your profile and shape it for the jobs you want.
      </p>
    )
  } else {
    body = (
      <ul className={styles.list}>
        {cvs.map((cv) => (
          <li key={cv.id} className={styles.row}>
            <Link to={`/cvs/${cv.id}`} className={styles.item}>
              <span className={styles.icon}>
                <Icon src={fileIcon} size={18} />
              </span>
              <span className={styles.text}>
                <span className={styles.name}>
                  {cv.name}
                  {cv.is_default ? <span className={styles.default}>Default</span> : null}
                </span>
                <span className={styles.meta}>
                  {`${TEMPLATE_LABELS[cv.template] ?? cv.template} · Edited ${edited(cv.updated_at)}`}
                </span>
              </span>
            </Link>
            <CvRowActions cv={cv} full={full} onRename={() => setRenaming(cv)} />
          </li>
        ))}
      </ul>
    )
  }

  return (
    <div className={styles.page}>
      <div className={styles.heading}>
        <div>
          <h1 className={styles.title}>My CVs</h1>
          <p className={styles.subtitle}>
            {`Keep up to ${CV_LIMITS.cvs}, one for each kind of role you apply for.`}
          </p>
        </div>
        <Button
          type="primary"
          icon={<Icon src={plusIcon} size={12} />}
          disabled={isPending || isError || full}
          onClick={() => setCreating(true)}
        >
          New CV
        </Button>
      </div>
      {full ? (
        <Alert
          type="info"
          showIcon
          title={`You have ${CV_LIMITS.cvs} CVs, the most you can keep. Delete one to start another.`}
        />
      ) : null}
      {body}
      <NewCvModal open={creating} onClose={() => setCreating(false)} />
      <RenameCvModal cv={renaming} onClose={() => setRenaming(null)} />
    </div>
  )
}

export default CvListPage
