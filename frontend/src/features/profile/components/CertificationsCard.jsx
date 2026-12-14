import { useState } from 'react'

import { TrophyOutlined } from '@ant-design/icons'

import { monthLabel } from '../lib/portfolio'

import { AddPrompt, EditMenu, ViewAll } from './CardActions'
import styles from './Portfolio.module.css'
import ProfileCard from './ProfileCard'

const SHOWN = 2

/** Certificates from the CV. The platform does not check them, so none says "Verified". */
function CertificationsCard({ certifications, isOwn = false }) {
  const [all, setAll] = useState(false)
  if (!certifications.length && !isOwn) return null

  const visible = all ? certifications : certifications.slice(0, SHOWN)

  return (
    <ProfileCard
      id="certifications"
      title="Certifications"
      icon={<TrophyOutlined />}
      extra={
        <>
          {certifications.length > SHOWN ? (
            <ViewAll open={all} onToggle={() => setAll(!all)} />
          ) : null}
          {isOwn ? (
            <EditMenu name="Certifications" links={[{ to: '/cvs', label: 'Edit in CV Builder' }]} />
          ) : null}
        </>
      }
    >
      {certifications.length ? (
        <ul className={styles.items}>
          {visible.map((certificate) => {
            const issued = monthLabel(certificate.end || certificate.start)
            return (
              <li key={`${certificate.title}-${certificate.organisation}`} className={styles.item}>
                <span className={styles.badge} aria-hidden="true">
                  <TrophyOutlined />
                </span>
                <div className={styles.body}>
                  <h3 className={styles.name}>{certificate.title || certificate.organisation}</h3>
                  <p className={styles.sub}>
                    {[certificate.organisation, issued ? `Issued: ${issued}` : '']
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      ) : (
        <AddPrompt>No certifications yet.</AddPrompt>
      )}
    </ProfileCard>
  )
}

export default CertificationsCard
